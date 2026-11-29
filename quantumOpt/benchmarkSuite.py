import numpy as np
import pandas as pd
from qiskit import QuantumCircuit
from qiskit_aer import AerSimulator
from qiskit_aer.noise import NoiseModel, ReadoutError, depolarizing_error
from scipy.optimize import minimize
from scipy.stats import ttest_ind

from quantumOpt.femSolver import FILAMENT_MATERIALS, solveFem
from quantumOpt.meshBuilder import buildGridMesh
from quantumOpt.meshCompiler import (
    compileMeshAware,
    compileSabreDefault,
    extractHardwareGraph,
)
from quantumOpt.quboModel import (
    annealQubo,
    buildSparseQubo,
    calcApproxRatio,
    energyBounds,
    exactQuboSolve,
)


def compactActiveCircuit(transpiled, backend):
    # Remap active physical qubits to [0..N-1] so Aer simulates N qubits instead of 127
    activePhys = set()
    for inst in transpiled.data:
        for q in inst.qubits:
            activePhys.add(transpiled.find_bit(q).index)

    sortedPhys = sorted(activePhys)
    physToCompact = {p: idx for idx, p in enumerate(sortedPhys)}
    compactQc = QuantumCircuit(len(sortedPhys), transpiled.num_clbits)

    for inst in transpiled.data:
        newQ = [compactQc.qubits[physToCompact[transpiled.find_bit(q).index]] for q in inst.qubits]
        newC = [compactQc.clbits[transpiled.find_bit(c).index] for c in inst.clbits]
        compactQc.append(inst.operation, newQ, newC)

    _, nodeErrors, edgeErrors = extractHardwareGraph(backend)
    noiseModel = NoiseModel()

    target = getattr(backend, "target", None)
    twoQOps = [op for op in ("ecr", "cz", "cx") if target is not None and op in target]
    twoQGate = twoQOps[0] if twoQOps else "ecr"

    for phys, cIdx in physToCompact.items():
        err1q = float(np.clip(nodeErrors.get(phys, 0.01) * 0.1, 1e-4, 0.05))
        noiseModel.add_quantum_error(depolarizing_error(err1q, 1), ["sx", "x", "rz"], [cIdx])
        roErr = float(np.clip(nodeErrors.get(phys, 0.01) * 1.5, 0.005, 0.08))
        noiseModel.add_readout_error(
            ReadoutError([[1.0 - roErr, roErr], [roErr, 1.0 - roErr]]), [cIdx]
        )

    for (p1, p2), err2q in edgeErrors.items():
        if p1 in physToCompact and p2 in physToCompact:
            c1, c2 = physToCompact[p1], physToCompact[p2]
            errObj = depolarizing_error(float(np.clip(err2q, 1e-3, 0.15)), 2)
            noiseModel.add_quantum_error(errObj, [twoQGate], [c1, c2])
            noiseModel.add_quantum_error(errObj, [twoQGate], [c2, c1])

    return compactQc, noiseModel, physToCompact


def evalCountsEnergy(counts, qubo):
    totalShots = sum(counts.values())
    expEnergy = 0.0
    bestBits = ""
    bestEnergy = float("inf")

    for rawBits, cnt in counts.items():
        # Qiskit returns little endian bitstrings, reverse so index i matches element i
        bits = rawBits.replace(" ", "")[::-1][: qubo.numVars]
        e = qubo.evalQubo(bits)
        expEnergy += (cnt / totalShots) * e
        if e < bestEnergy:
            bestEnergy = e
            bestBits = bits

    return float(expEnergy), bestBits, float(bestEnergy)


def estimateEnergyBounds(qubo, seed=42):
    if qubo.numVars <= 16:
        return energyBounds(qubo), "Exact"
    # For larger meshes (>16 qubits), estimate bounds via high effort Simulated Annealing
    _, eMin = annealQubo(qubo, numReads=30, steps=600, seed=seed)
    # Invert QUBO sign to estimate upper energy bound
    rng = np.random.default_rng(seed)
    randSamples = [qubo.evalQubo(rng.integers(0, 2, size=qubo.numVars)) for _ in range(250)]
    eMax = max(randSamples)
    if eMax <= eMin + 1e-9:
        eMax = eMin + 1.0
    return (float(eMin), float(eMax)), "Simulated Annealing Ref"


def runQaoaCircuitEval(transpiled, qubo, backend, useNoise=True, shots=1024, maxIter=30, seed=42, bounds=None):
    compactQc, noiseModel, _ = compactActiveCircuit(transpiled, backend)
    params = list(compactQc.parameters)
    rng = np.random.default_rng(seed)

    # Automatically switch to Matrix Product State tensor network simulator above 12 qubits
    simMethod = "matrix_product_state" if compactQc.num_qubits > 12 else "automatic"
    simOpts = {"matrix_product_state_max_bond_dimension": 32} if simMethod == "matrix_product_state" else {}

    idealSim = AerSimulator(method=simMethod, seed_simulator=seed, **simOpts)
    evalSim = (
        AerSimulator(method=simMethod, noise_model=noiseModel, seed_simulator=seed, **simOpts)
        if useNoise
        else AerSimulator(method=simMethod, seed_simulator=seed, **simOpts)
    )

    def objFn(theta):
        bound = compactQc.assign_parameters(dict(zip(params, theta)))
        counts = idealSim.run(bound, shots=shots).result().get_counts()
        expE, _, _ = evalCountsEnergy(counts, qubo)
        return expE

    x0 = rng.uniform(0.1, np.pi / 2.0, size=len(params))
    opt = minimize(objFn, x0, method="COBYLA", options={"maxiter": maxIter})

    boundOpt = compactQc.assign_parameters(dict(zip(params, opt.x)))
    finalCounts = evalSim.run(boundOpt, shots=shots).result().get_counts()
    expE, bestBits, bestE = evalCountsEnergy(finalCounts, qubo)

    if bounds is None:
        (eMin, eMax), _ = estimateEnergyBounds(qubo, seed=seed)
    else:
        eMin, eMax = bounds

    return {
        "expectedEnergy": expE,
        "bestEnergy": bestE,
        "bestBitstring": bestBits,
        "expectedAR": calcApproxRatio(expE, eMin, eMax),
        "bestAR": calcApproxRatio(bestE, eMin, eMax),
        "optParams": opt.x.tolist(),
        "simBackendMethod": simMethod,
    }


def runScalingSweep(meshGrids, shapeName="cantilever", backend=None, matInfo=None, pLayers=2, trials=5):
    if matInfo is None:
        matInfo = FILAMENT_MATERIALS["PLA"]

    rows = []
    for gx, gy in meshGrids:
        mesh = buildGridMesh(shapeName=shapeName, gridX=gx, gridY=gy)
        femOut = solveFem(mesh, np.ones(mesh.numElems), matInfo)
        qubo = buildSparseQubo(mesh, femOut["sensitivities"])

        for trial in range(trials):
            seed = 100 + trial
            mRes = compileMeshAware(qubo, mesh, backend, pLayers=pLayers, seed=seed)
            sRes = compileSabreDefault(qubo, mesh, backend, pLayers=pLayers, seed=seed)

            for r in (mRes, sRes):
                rows.append(
                    {
                        "shapeName": shapeName,
                        "grid": f"{gx}x{gy}",
                        "numQubits": r["numQubits"],
                        "trial": trial,
                        "method": r["method"],
                        "depth": r["depth"],
                        "twoQubitGates": r["twoQubitGates"],
                        "swapCount": r["swapCount"],
                        "totalGates": r["totalGates"],
                        "meanEdgeHops": r["meanEdgeHops"],
                        "compileTimeSec": r["compileTimeSec"],
                    }
                )

    return pd.DataFrame(rows)


def runNoiseSweep(qubo, mesh, backend, pLayers=1, trials=10, shots=1024, maxIter=25):
    (eMin, eMax), refType = estimateEnergyBounds(qubo)
    if qubo.numVars <= 16:
        exactBits, _ = exactQuboSolve(qubo)
    else:
        exactBits, _ = annealQubo(qubo, numReads=30, steps=600, seed=42)

    rows = []
    for trial in range(trials):
        seed = 200 + trial

        saBits, saE = annealQubo(qubo, numReads=20, steps=400, seed=seed)
        rows.append(
            {
                "trial": trial,
                "method": "Simulated Annealing",
                "regime": "Classical",
                "depth": 0,
                "twoQubitGates": 0,
                "expectedAR": calcApproxRatio(saE, eMin, eMax),
                "bestAR": calcApproxRatio(saE, eMin, eMax),
                "bestBitstring": saBits,
            }
        )

        mRes = compileMeshAware(qubo, mesh, backend, pLayers=pLayers, seed=seed, addMeasure=True)
        sRes = compileSabreDefault(qubo, mesh, backend, pLayers=pLayers, seed=seed, addMeasure=True)

        for r in (mRes, sRes):
            for useNoise, regime in ((False, "Noiseless"), (True, "IBM Noise Model")):
                ev = runQaoaCircuitEval(
                    r["circuit"],
                    qubo=qubo,
                    backend=backend,
                    useNoise=useNoise,
                    shots=shots,
                    maxIter=maxIter,
                    seed=seed,
                    bounds=(eMin, eMax),
                )
                rows.append(
                    {
                        "trial": trial,
                        "method": r["method"],
                        "regime": regime,
                        "depth": r["depth"],
                        "twoQubitGates": r["twoQubitGates"],
                        "expectedAR": ev["expectedAR"],
                        "bestAR": ev["bestAR"],
                        "bestBitstring": ev["bestBitstring"],
                    }
                )

    df = pd.DataFrame(rows)
    df.attrs["exactBitstring"] = exactBits
    df.attrs["exactEnergy"] = eMin
    df.attrs["referenceType"] = refType
    return df


def welchTTest(df, metricName, groupA="Mesh Aware", groupB="Default SabreLayout", alpha=0.05):
    a = df.loc[df["method"] == groupA, metricName].dropna().to_numpy(dtype=np.float64)
    b = df.loc[df["method"] == groupB, metricName].dropna().to_numpy(dtype=np.float64)

    meanA = float(np.mean(a))
    stdA = float(np.std(a, ddof=1)) if len(a) > 1 else 0.0
    meanB = float(np.mean(b))
    stdB = float(np.std(b, ddof=1)) if len(b) > 1 else 0.0

    if len(a) >= 2 and len(b) >= 2 and (stdA > 0 or stdB > 0):
        tStat, pVal = ttest_ind(a, b, equal_var=False)
        tStatF, pValF = float(tStat), float(pVal)
    else:
        tStatF, pValF = 0.0, 1.0

    pctChange = ((meanA - meanB) / abs(meanB) * 100.0) if abs(meanB) > 1e-12 else 0.0
    return {
        "metric": metricName,
        "groupA": groupA,
        "groupB": groupB,
        "meanA": meanA,
        "stdA": stdA,
        "meanB": meanB,
        "stdB": stdB,
        "pctChange": pctChange,
        "tStat": tStatF,
        "pValue": pValF,
        "significant": bool(pValF < alpha),
    }
