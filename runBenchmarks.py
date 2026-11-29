from pathlib import Path

import numpy as np

from quantumOpt.benchmarkSuite import runNoiseSweep, runScalingSweep, welchTTest
from quantumOpt.femSolver import FILAMENT_MATERIALS, solveFem
from quantumOpt.meshBuilder import buildGridMesh
from quantumOpt.meshCompiler import loadIbmBackend
from quantumOpt.quboModel import calibrateLagrangeQubo


def main():
    outDir = Path("results")
    outDir.mkdir(exist_ok=True)
    backend = loadIbmBackend("FakeBrisbane")

    print("Tier 1: Compilation Scaling Benchmark (8 to 100 Qubits on FakeBrisbane)")
    grids = [(2, 2), (4, 2), (4, 3), (5, 4), (6, 5), (8, 5), (10, 5)]
    dfScale = runScalingSweep(grids, shapeName="cantilever", backend=backend, pLayers=2, trials=5)
    dfScale.to_csv(outDir / "tier1Scaling.csv", index=False)
    print(dfScale.groupby(["numQubits", "method"])[["depth", "twoQubitGates", "swapCount"]].mean())

    print("\nTier 2: Noiseless vs IBM Noise Model QAOA Benchmark (8 Qubits, 10 Trials)")
    mesh = buildGridMesh("cantilever", gridX=2, gridY=2)
    femOut = solveFem(mesh, np.ones(mesh.numElems), FILAMENT_MATERIALS["PETG CF"])
    qubo = calibrateLagrangeQubo(mesh, femOut["sensitivities"], volFrac=0.5)
    dfNoise = runNoiseSweep(qubo, mesh, backend, pLayers=1, trials=10, shots=1024, maxIter=25)
    dfNoise.to_csv(outDir / "tier2Noise.csv", index=False)

    noisy = dfNoise[dfNoise["regime"] == "IBM Noise Model"]
    stats = welchTTest(noisy, metricName="expectedAR")
    print(f"Noisy Expected AR: Mesh Aware = {stats['meanA']:.4f} vs Sabre = {stats['meanB']:.4f} (p = {stats['pValue']:.4f})")


if __name__ == "__main__":
    main()
