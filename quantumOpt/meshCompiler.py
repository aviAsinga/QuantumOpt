import time
from collections import deque

import networkx as nx
import numpy as np
from qiskit import QuantumCircuit, transpile
from qiskit.circuit import ParameterVector
from qiskit.transpiler import AnalysisPass, Layout


def loadIbmBackend(backendName="FakeBrisbane"):
    from qiskit_ibm_runtime.fake_provider import FakeBrisbane, FakeSherbrooke

    registry = {
        "FakeBrisbane": FakeBrisbane,
        "FakeSherbrooke": FakeSherbrooke,
    }
    if backendName not in registry:
        raise ValueError(f"Unsupported backend {backendName}")
    return registry[backendName]()


def colorDualEdges(edgeList):
    layers = []
    usedPerLayer = []

    deg = {}
    for u, v in edgeList:
        deg[u] = deg.get(u, 0) + 1
        deg[v] = deg.get(v, 0) + 1
    ordered = sorted(edgeList, key=lambda e: -(deg[e[0]] + deg[e[1]]))

    for u, v in ordered:
        placed = False
        for idx, usedSet in enumerate(usedPerLayer):
            if u not in usedSet and v not in usedSet:
                layers[idx].append((u, v))
                usedSet.add(u)
                usedSet.add(v)
                placed = True
                break
        if not placed:
            layers.append([(u, v)])
            usedPerLayer.append({u, v})

    return layers


def buildQaoaCircuit(qubo, pLayers=1, useEdgeColor=True, customEdges=None, addMeasure=False):
    n = qubo.numVars
    qc = QuantumCircuit(n, name=f"qaoaSto{'Colored' if useEdgeColor else 'Seq'}P{pLayers}")
    gammas = ParameterVector("gamma", pLayers)
    betas = ParameterVector("beta", pLayers)

    qc.h(range(n))

    edges = list(customEdges) if customEdges is not None else list(qubo.isingJ.keys())
    edgeGroups = colorDualEdges(edges) if useEdgeColor else [edges]

    for layerIdx in range(pLayers):
        gamma = gammas[layerIdx]
        beta = betas[layerIdx]

        for i in range(n):
            hVal = float(qubo.isingH[i])
            if abs(hVal) > 1e-12:
                qc.rz(2.0 * gamma * hVal, i)

        for group in edgeGroups:
            for u, v in group:
                key = (u, v) if u < v else (v, u)
                jVal = float(qubo.isingJ[key])
                if abs(jVal) > 1e-12:
                    qc.rzz(2.0 * gamma * jVal, u, v)

        for i in range(n):
            qc.rx(2.0 * beta, i)

    if addMeasure:
        qc.measure_all()

    return qc


def extractHardwareGraph(backend):
    cm = backend.coupling_map
    hwGraph = nx.Graph()
    hwGraph.add_nodes_from(range(backend.num_qubits))
    for u, v in cm.get_edges():
        hwGraph.add_edge(int(u), int(v))

    edgeErrors = {}
    nodeErrors = {q: 0.01 for q in hwGraph.nodes}

    target = getattr(backend, "target", None)
    twoQOps = [op for op in ("ecr", "cz", "cx") if target is not None and op in target]
    if target is not None and twoQOps:
        opProps = target[twoQOps[0]]
        for pair, prop in opProps.items():
            if prop is not None and prop.error is not None:
                a, b = int(pair[0]), int(pair[1])
                key = (a, b) if a < b else (b, a)
                err = float(prop.error)
                edgeErrors[key] = min(edgeErrors.get(key, err), err)

        for q in hwGraph.nodes:
            inc = [edgeErrors.get((min(q, nb), max(q, nb)), 0.01) for nb in hwGraph.neighbors(q)]
            if inc:
                nodeErrors[q] = float(np.mean(inc))

    for u, v in hwGraph.edges():
        key = (u, v) if u < v else (v, u)
        edgeErrors.setdefault(key, 0.01)

    return hwGraph, nodeErrors, edgeErrors


class MeshAwareMapper(AnalysisPass):
    def __init__(self, mesh, backend, numSeeds=8, refineSteps=120):
        super().__init__()
        self.mesh = mesh
        self.backend = backend
        self.numSeeds = numSeeds
        self.refineSteps = refineSteps
        self.bestMap = {}

    def computeMapping(self):
        hwGraph, nodeErrors, edgeErrors = extractHardwareGraph(self.backend)
        nLogical = self.mesh.numElems
        if nLogical > hwGraph.number_of_nodes():
            raise ValueError(f"Mesh needs {nLogical} qubits but backend only has {hwGraph.number_of_nodes()}")

        distMap = dict(nx.all_pairs_shortest_path_length(hwGraph))
        dualG = self.mesh.dualGraph()
        dualEdges = self.mesh.dualEdges
        dualNbs = {u: list(dualG.neighbors(u)) for u in range(nLogical)}

        centerPt = self.mesh.elemCentroids.mean(axis=0)
        centerDists = np.linalg.norm(self.mesh.elemCentroids - centerPt, axis=1)
        startLogical = int(
            min(range(nLogical), key=lambda u: (-len(dualNbs[u]), float(centerDists[u])))
        )

        bfsOrder = []
        seenLogical = {startLogical}
        q = deque([startLogical])
        while q:
            curr = q.popleft()
            bfsOrder.append(curr)
            for nb in sorted(dualNbs[curr], key=lambda v: -len(dualNbs[v])):
                if nb not in seenLogical:
                    seenLogical.add(nb)
                    q.append(nb)
        for u in range(nLogical):
            if u not in seenLogical:
                bfsOrder.append(u)

        hwClose = nx.closeness_centrality(hwGraph)
        seedHubs = sorted(
            hwGraph.nodes,
            key=lambda p: (-(hwGraph.degree(p) >= 3), nodeErrors[p] * 5.0 - hwClose[p]),
        )[: max(1, min(self.numSeeds, hwGraph.number_of_nodes()))]

        def scoreMap(mapping):
            total = 0.0
            for u, v in dualEdges:
                pu, pv = mapping[u], mapping[v]
                d = distMap[pu][pv]
                err = edgeErrors.get((min(pu, pv), max(pu, pv)), 0.015) if d == 1 else 0.03 * d
                total += (d - 1) * 3.0 + err
            return total

        bestGlobalMap = {}
        bestGlobalScore = float("inf")

        for seedPhys in seedHubs:
            mapping = {bfsOrder[0]: int(seedPhys)}
            usedPhys = {int(seedPhys)}

            for u in bfsOrder[1:]:
                placedNbs = [v for v in dualNbs[u] if v in mapping]

                candPool = set()
                for v in placedNbs:
                    for pNb in hwGraph.neighbors(mapping[v]):
                        if pNb not in usedPhys:
                            candPool.add(int(pNb))
                if not candPool:
                    for v in placedNbs:
                        for pNb in hwGraph.neighbors(mapping[v]):
                            for pNb2 in hwGraph.neighbors(pNb):
                                if pNb2 not in usedPhys:
                                    candPool.add(int(pNb2))
                if not candPool:
                    candPool = {int(p) for p in hwGraph.nodes if p not in usedPhys}

                def candCost(p):
                    if not placedNbs:
                        return nodeErrors[p]
                    c = 0.0
                    for v in placedNbs:
                        pv = mapping[v]
                        d = distMap[p][pv]
                        c += (d - 1) * 3.0 + (
                            edgeErrors.get((min(p, pv), max(p, pv)), 0.015) if d == 1 else 0.03 * d
                        )
                    unplacedDeg = len(dualNbs[u]) - len(placedNbs)
                    freeHwDeg = sum(1 for nb in hwGraph.neighbors(p) if nb not in usedPhys)
                    if freeHwDeg < unplacedDeg:
                        c += 0.4 * (unplacedDeg - freeHwDeg)
                    return c + 0.1 * nodeErrors[p]

                chosen = min(candPool, key=candCost)
                mapping[u] = chosen
                usedPhys.add(chosen)

            # Local refinement moving stretched endpoints to adjacent free qubits or swapping pairs
            currScore = scoreMap(mapping)
            for _ in range(self.refineSteps):
                improved = False
                badEdges = [(u, v) for u, v in dualEdges if distMap[mapping[u]][mapping[v]] > 1]
                if not badEdges:
                    break
                for u, v in badEdges:
                    for targetL, anchorL in ((u, v), (v, u)):
                        oldP = mapping[targetL]
                        anchorP = mapping[anchorL]
                        for candP in hwGraph.neighbors(anchorP):
                            if candP in usedPhys:
                                continue
                            mapping[targetL] = int(candP)
                            nextScore = scoreMap(mapping)
                            if nextScore + 1e-9 < currScore:
                                usedPhys.remove(oldP)
                                usedPhys.add(int(candP))
                                currScore = nextScore
                                improved = True
                                break
                            mapping[targetL] = oldP
                        if improved:
                            break
                    if improved:
                        break
                if not improved:
                    badNodes = list({x for edge in badEdges for x in edge})
                    for iA in range(len(badNodes)):
                        for iB in range(iA + 1, len(badNodes)):
                            la, lb = badNodes[iA], badNodes[iB]
                            mapping[la], mapping[lb] = mapping[lb], mapping[la]
                            nextScore = scoreMap(mapping)
                            if nextScore + 1e-9 < currScore:
                                currScore = nextScore
                                improved = True
                                break
                            mapping[la], mapping[lb] = mapping[lb], mapping[la]
                        if improved:
                            break
                if not improved:
                    break

            if currScore < bestGlobalScore:
                bestGlobalScore = currScore
                bestGlobalMap = mapping.copy()

        self.bestMap = bestGlobalMap
        return bestGlobalMap

    def run(self, dag):
        mapping = self.computeMapping()
        qubits = dag.qubits
        self.property_set["layout"] = Layout({qubits[l]: p for l, p in mapping.items()})


def countCircuitStats(qc):
    ops = qc.count_ops()
    twoQNames = {"cx", "cz", "ecr", "rzz", "swap", "iswap"}
    twoQ = sum(int(cnt) for name, cnt in ops.items() if name in twoQNames)
    swaps = int(ops.get("swap", 0))
    total = sum(int(cnt) for name, cnt in ops.items() if name not in {"barrier", "measure"})
    return int(qc.depth()), twoQ, swaps, total


def calcMeanEdgeHops(mesh, mapping, backend):
    hwGraph, _, _ = extractHardwareGraph(backend)
    if not mesh.dualEdges:
        return 1.0
    hops = [nx.shortest_path_length(hwGraph, mapping[u], mapping[v]) for u, v in mesh.dualEdges]
    return float(np.mean(hops))


def readLayoutDict(transpiled, numLogical):
    layout = getattr(transpiled, "layout", None)
    if layout is not None:
        try:
            idxLayout = layout.initial_index_layout(filter_ancillas=True)
            if len(idxLayout) >= numLogical:
                return {i: int(idxLayout[i]) for i in range(numLogical)}
        except Exception:
            pass
    return {i: i for i in range(numLogical)}


def compileMeshAware(qubo, mesh, backend, pLayers=1, optLevel=3, seed=42, addMeasure=False):
    t0 = time.perf_counter()

    mapper = MeshAwareMapper(mesh=mesh, backend=backend)
    mapping = mapper.computeMapping()
    initLayout = [mapping[i] for i in range(mesh.numElems)]

    hwGraph, _, _ = extractHardwareGraph(backend)
    adjEdges = [(u, v) for (u, v) in qubo.isingJ.keys() if hwGraph.has_edge(mapping[u], mapping[v])]
    farEdges = [(u, v) for (u, v) in qubo.isingJ.keys() if not hwGraph.has_edge(mapping[u], mapping[v])]

    qc = buildQaoaCircuit(
        qubo,
        pLayers=pLayers,
        useEdgeColor=True,
        customEdges=adjEdges + farEdges,
        addMeasure=addMeasure,
    )

    transpiled = transpile(
        qc,
        backend=backend,
        initial_layout=initLayout,
        routing_method="sabre",
        optimization_level=optLevel,
        seed_transpiler=seed,
    )
    elapsed = time.perf_counter() - t0

    depth, twoQ, swaps, total = countCircuitStats(transpiled)
    idealTwoQ = 2 * len(qubo.isingJ) * pLayers
    inferredSwaps = max(swaps, max(0, (twoQ - idealTwoQ) // 3))

    return {
        "method": "Mesh Aware",
        "numQubits": mesh.numElems,
        "pLayers": pLayers,
        "depth": depth,
        "twoQubitGates": twoQ,
        "swapCount": inferredSwaps,
        "totalGates": total,
        "compileTimeSec": elapsed,
        "layoutMap": mapping,
        "meanEdgeHops": calcMeanEdgeHops(mesh, mapping, backend),
        "circuit": transpiled,
    }


def compileSabreDefault(qubo, mesh, backend, pLayers=1, optLevel=3, seed=42, addMeasure=False):
    t0 = time.perf_counter()

    qc = buildQaoaCircuit(qubo, pLayers=pLayers, useEdgeColor=False, addMeasure=addMeasure)
    transpiled = transpile(
        qc,
        backend=backend,
        layout_method="sabre",
        routing_method="sabre",
        optimization_level=optLevel,
        seed_transpiler=seed,
    )
    elapsed = time.perf_counter() - t0

    depth, twoQ, swaps, total = countCircuitStats(transpiled)
    idealTwoQ = 2 * len(qubo.isingJ) * pLayers
    inferredSwaps = max(swaps, max(0, (twoQ - idealTwoQ) // 3))
    mapping = readLayoutDict(transpiled, mesh.numElems)

    return {
        "method": "Default SabreLayout",
        "numQubits": mesh.numElems,
        "pLayers": pLayers,
        "depth": depth,
        "twoQubitGates": twoQ,
        "swapCount": inferredSwaps,
        "totalGates": total,
        "compileTimeSec": elapsed,
        "layoutMap": mapping,
        "meanEdgeHops": calcMeanEdgeHops(mesh, mapping, backend),
        "circuit": transpiled,
    }
