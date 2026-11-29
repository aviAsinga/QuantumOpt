import struct

import numpy as np

from quantumOpt.benchmarkSuite import runNoiseSweep, runScalingSweep, welchTTest
from quantumOpt.explainerAnimations import (
    buildClassicalAnimationHtml,
    buildQuantumAnimationHtml,
)
from quantumOpt.femSolver import FILAMENT_MATERIALS, buildGlobalStiffness, solveFem
from quantumOpt.meshBuilder import (
    buildCustomMesh,
    buildGridMesh,
    readGmshFile,
    saveGmshFile,
)
from quantumOpt.meshCompiler import (
    MeshAwareMapper,
    colorDualEdges,
    compileMeshAware,
    compileSabreDefault,
    loadIbmBackend,
)
from quantumOpt.quboModel import (
    annealQubo,
    buildSparseQubo,
    calcApproxRatio,
    calibrateLagrangeQubo,
    energyBounds,
    exactQuboSolve,
)
from quantumOpt.simpBaseline import runSimp
from quantumOpt.stlExporter import (
    buildExtrudedMeshGeometry,
    enforceConnectedTopology,
    estimatePhysicalPerformance,
    exportWatertightStl,
)


def testMeshAreasAndDualDegree():
    mesh = buildGridMesh("cantilever", gridX=4, gridY=2, spanW=2.0, spanH=1.0)
    assert mesh.numElems == 16
    assert mesh.numNodes == 15
    np.testing.assert_allclose(mesh.elemAreas.sum(), 2.0, atol=1e-10)
    np.testing.assert_array_equal(mesh.dualAdj, mesh.dualAdj.T)
    assert mesh.dualAdj.sum(axis=1).max() <= 3


def testGmshRoundTrip(tmp_path):
    mesh = buildGridMesh("cantilever", gridX=3, gridY=2)
    mshFile = saveGmshFile(mesh, tmp_path / "cantilever.msh")
    loaded = readGmshFile(mshFile, shapeName="cantilever")
    assert loaded.numElems == mesh.numElems
    np.testing.assert_array_equal(loaded.dualAdj, mesh.dualAdj)


def testFemAndSimpConvergence():
    mesh = buildGridMesh("cantilever", gridX=6, gridY=3)
    mat = FILAMENT_MATERIALS["PLA"]
    kMat = buildGlobalStiffness(mesh, np.ones(mesh.numElems), mat)
    diff = np.abs((kMat - kMat.T).data).max() if (kMat - kMat.T).nnz > 0 else 0.0
    assert diff < 1e-6

    simpRes = runSimp(mesh, mat, volFrac=0.5, maxIter=40)
    assert simpRes["finalCompliance"] < simpRes["compHistory"][0]
    actualVf = float(simpRes["densities"] @ mesh.elemAreas) / float(mesh.elemAreas.sum())
    assert abs(actualVf - 0.5) < 0.03


def testQuboSparsityAndIsingMatch():
    mesh = buildGridMesh("cantilever", gridX=2, gridY=2)
    femOut = solveFem(mesh, np.ones(mesh.numElems), FILAMENT_MATERIALS["PLA"])
    qubo = buildSparseQubo(mesh, femOut["sensitivities"], muVol=0.5, lamSmooth=0.2)
    assert set(qubo.quadTerms.keys()) == set(mesh.dualEdges)

    for state in range(1 << mesh.numElems):
        bits = [(state >> i) & 1 for i in range(mesh.numElems)]
        np.testing.assert_allclose(qubo.evalQubo(bits), qubo.evalIsing(bits), atol=1e-10)

    calQubo = calibrateLagrangeQubo(mesh, femOut["sensitivities"], volFrac=0.5, seed=7)
    _, exactE = exactQuboSolve(calQubo)
    _, saE = annealQubo(calQubo, numReads=30, steps=500, seed=7)
    eMin, eMax = energyBounds(calQubo)
    assert calcApproxRatio(saE, eMin, eMax) >= 0.95
    assert exactE == eMin


def testMeshCompilerAndEdgeColoring():
    mesh = buildGridMesh("cantilever", gridX=4, gridY=3)
    layers = colorDualEdges(mesh.dualEdges)
    assert len(layers) <= 5

    femOut = solveFem(mesh, np.ones(mesh.numElems), FILAMENT_MATERIALS["PLA"])
    qubo = buildSparseQubo(mesh, femOut["sensitivities"])
    backend = loadIbmBackend("FakeBrisbane")

    mapper = MeshAwareMapper(mesh=mesh, backend=backend)
    mapping = mapper.computeMapping()
    assert len(set(mapping.values())) == mesh.numElems

    resMesh = compileMeshAware(qubo, mesh, backend, pLayers=2, seed=42)
    resSabre = compileSabreDefault(qubo, mesh, backend, pLayers=2, seed=42)
    assert resMesh["depth"] > 0 and resSabre["depth"] > 0


def testBenchmarksStlAndAnimations(tmp_path):
    backend = loadIbmBackend("FakeBrisbane")
    dfScale = runScalingSweep([(2, 2)], shapeName="cantilever", backend=backend, pLayers=1, trials=2)
    tRes = welchTTest(dfScale, metricName="depth")
    assert 0.0 <= tRes["pValue"] <= 1.0

    mesh = buildGridMesh("cantilever", gridX=2, gridY=2)
    femOut = solveFem(mesh, np.ones(mesh.numElems), FILAMENT_MATERIALS["PLA"])
    qubo = buildSparseQubo(mesh, femOut["sensitivities"])
    dfNoise = runNoiseSweep(qubo, mesh, backend, pLayers=1, trials=2, shots=256, maxIter=10)
    assert dfNoise["bestAR"].between(0.0, 1.0).all()

    rawMask = np.array([1, 0, 0, 0, 0, 0, 0, 1], dtype=np.int8)
    cleanMask = enforceConnectedTopology(mesh, rawMask)
    assert cleanMask.sum() >= 2

    geom = buildExtrudedMeshGeometry(mesh, cleanMask, thicknessMm=12.0, scaleMm=100.0)
    assert len(geom["i"]) > 0

    stlFile = exportWatertightStl(mesh, cleanMask, thicknessMm=12.0, scaleMm=100.0, outPath=tmp_path / "beam.stl")
    raw = stlFile.read_bytes()
    triCount = struct.unpack("<I", raw[80:84])[0]
    assert len(raw) == 84 + 50 * triCount

    est = estimatePhysicalPerformance(mesh, cleanMask, 1.0, 1.4)
    assert 0.0 <= est["materialEliminatedPct"] <= 100.0

    assert "<svg" in buildClassicalAnimationHtml()
    assert "<svg" in buildQuantumAnimationHtml()


def testCustomGeometryAndMpsSimulation():
    grid = np.array([[1, 1, 1], [1, 0, 1]], dtype=bool)
    cMesh = buildCustomMesh(grid, supportEdge="both", loadPos="topCenter")
    assert cMesh.numElems == 10
    assert cMesh.dualAdj.sum(axis=1).max() <= 3

    # Test MPS tensor network simulation path on 16 qubits (> 12 threshold)
    mesh16 = buildGridMesh("cantilever", gridX=4, gridY=2)
    fem16 = solveFem(mesh16, np.ones(mesh16.numElems), FILAMENT_MATERIALS["PLA"])
    qubo16 = buildSparseQubo(mesh16, fem16["sensitivities"])
    backend = loadIbmBackend("FakeBrisbane")
    dfMps = runNoiseSweep(qubo16, mesh16, backend, pLayers=1, trials=1, shots=128, maxIter=4)
    assert dfMps["bestAR"].between(0.0, 1.0).all()
