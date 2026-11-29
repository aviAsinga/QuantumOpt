import struct
from collections import Counter, deque
from pathlib import Path

import networkx as nx
import numpy as np


def enforceConnectedTopology(mesh, binaryMask):
    mask = np.asarray(binaryMask, dtype=np.int8).copy()
    if mask.sum() == 0:
        return mask

    # Find elements touching fixed supports and load nodes
    fixedSet = set(int(n) for n in mesh.fixedNodes)
    loadSet = set(int(n) for n in mesh.loadNodes)
    supportElems = [e for e in range(mesh.numElems) if any(int(n) in fixedSet for n in mesh.triElements[e])]
    loadElems = [e for e in range(mesh.numElems) if any(int(n) in loadSet for n in mesh.triElements[e])]

    dualG = mesh.dualGraph()
    kept = set(int(i) for i in np.where(mask > 0)[0])

    # Ensure at least one support and one load element are active and connected
    if supportElems and loadElems:
        sAnchor = next((e for e in supportElems if e in kept), supportElems[0])
        lAnchor = next((e for e in loadElems if e in kept), loadElems[0])
        kept.add(sAnchor)
        kept.add(lAnchor)
        subG = dualG.subgraph(kept)
        if not nx.has_path(subG, sAnchor, lAnchor):
            # Bridge shortest path in full dual graph so load transfers to support
            bridge = nx.shortest_path(dualG, sAnchor, lAnchor)
            kept.update(bridge)
            subG = dualG.subgraph(kept)

        # Keep only the connected component containing the load path (removes floating islands)
        comp = nx.node_connected_component(subG, sAnchor)
        cleanMask = np.zeros(mesh.numElems, dtype=np.int8)
        for e in comp:
            cleanMask[e] = 1
        return cleanMask

    return mask


def buildExtrudedMeshGeometry(mesh, binaryMask, thicknessMm=12.0, scaleMm=100.0):
    if isinstance(binaryMask, str):
        mask = np.array([int(c) for c in binaryMask], dtype=np.int8)
    else:
        mask = np.asarray(binaryMask, dtype=np.int8)

    if mask.shape != (mesh.numElems,):
        raise ValueError(f"Mask shape {mask.shape} does not match {mesh.numElems} elements")

    keptIdx = np.where(mask > 0)[0]
    if len(keptIdx) == 0:
        raise ValueError("Cannot build geometry for an empty topology")

    xSpan = float(mesh.nodeCoords[:, 0].max() - mesh.nodeCoords[:, 0].min())
    scaleFactor = scaleMm / max(1e-12, xSpan)
    pts2d = (mesh.nodeCoords - mesh.nodeCoords.min(axis=0)) * scaleFactor

    nNodes = mesh.numNodes
    # Bottom vertices: 0..nNodes-1, Top vertices: nNodes..2*nNodes-1
    vertsBot = np.column_stack([pts2d, np.zeros(nNodes, dtype=np.float64)])
    vertsTop = np.column_stack([pts2d, np.full(nNodes, thicknessMm, dtype=np.float64)])
    verts3d = np.vstack([vertsBot, vertsTop])

    triI, triJ, triK = [], [], []
    directedEdges = Counter()

    for eIdx in keptIdx:
        n0, n1, n2 = int(mesh.triElements[eIdx, 0]), int(mesh.triElements[eIdx, 1]), int(mesh.triElements[eIdx, 2])
        # Top cap (+Z)
        triI.append(n0 + nNodes)
        triJ.append(n1 + nNodes)
        triK.append(n2 + nNodes)
        # Bottom cap (-Z)
        triI.append(n0)
        triJ.append(n2)
        triK.append(n1)

        directedEdges[(n0, n1)] += 1
        directedEdges[(n1, n2)] += 1
        directedEdges[(n2, n0)] += 1

    boundaryEdges = []
    for (u, v), cnt in directedEdges.items():
        if cnt > 0 and directedEdges.get((v, u), 0) == 0:
            boundaryEdges.append((u, v))
            # Outward side wall quad as 2 triangles
            triI.append(u)
            triJ.append(v)
            triK.append(v + nNodes)
            triI.append(u)
            triJ.append(v + nNodes)
            triK.append(u + nNodes)

    return {
        "verts": verts3d,
        "i": np.array(triI, dtype=np.int32),
        "j": np.array(triJ, dtype=np.int32),
        "k": np.array(triK, dtype=np.int32),
        "boundaryEdges": boundaryEdges,
        "keptCount": int(len(keptIdx)),
    }


def calcFacetNormal(v0, v1, v2):
    n = np.cross(v1 - v0, v2 - v0)
    norm = float(np.linalg.norm(n))
    return n / norm if norm > 1e-12 else np.array([0.0, 0.0, 0.0], dtype=np.float32)


def exportWatertightStl(mesh, binaryMask, thicknessMm=10.0, scaleMm=100.0, outPath="exports/topology.stl"):
    geom = buildExtrudedMeshGeometry(mesh, binaryMask, thicknessMm=thicknessMm, scaleMm=scaleMm)
    verts = geom["verts"]
    triI, triJ, triK = geom["i"], geom["j"], geom["k"]
    numFacets = len(triI)

    target = Path(outPath)
    target.parent.mkdir(parents=True, exist_ok=True)
    header = b"QuantumOpt Watertight Binary STL".ljust(80, b"\0")[:80]

    with target.open("wb") as f:
        f.write(header)
        f.write(struct.pack("<I", numFacets))
        for idx in range(numFacets):
            v0 = verts[triI[idx]]
            v1 = verts[triJ[idx]]
            v2 = verts[triK[idx]]
            n = calcFacetNormal(v0, v1, v2)
            f.write(
                struct.pack(
                    "<12fH",
                    float(n[0]), float(n[1]), float(n[2]),
                    float(v0[0]), float(v0[1]), float(v0[2]),
                    float(v1[0]), float(v1[1]), float(v1[2]),
                    float(v2[0]), float(v2[1]), float(v2[2]),
                    0,
                )
            )

    return target


def estimatePhysicalPerformance(mesh, binaryMask, fullCompliance, optCompliance):
    mask = np.asarray(binaryMask, dtype=np.float64)
    totalArea = float(mesh.elemAreas.sum())
    keptArea = float(np.dot(mask, mesh.elemAreas))
    retainedFrac = keptArea / max(1e-12, totalArea)
    eliminatedPct = (1.0 - retainedFrac) * 100.0

    # Relative stiffness scales inversely with compliance; stiffness to mass scales as (C_full / C_opt) / retainedFrac
    relStiffness = fullCompliance / max(1e-15, optCompliance)
    stiffnessToMassGain = relStiffness / max(1e-6, retainedFrac)

    return {
        "materialEliminatedPct": eliminatedPct,
        "volumeRetainedPct": retainedFrac * 100.0,
        "relativeStiffness": relStiffness,
        "stiffnessToMassRatioGain": stiffnessToMassGain,
        "estimatedDeflectionRatio": optCompliance / max(1e-15, fullCompliance),
    }
