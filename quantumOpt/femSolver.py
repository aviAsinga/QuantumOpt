import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve


FILAMENT_MATERIALS = {
    "PLA": {
        "name": "PLA",
        "youngsMod": 3.5e9,
        "poisson": 0.35,
        "massDensity": 1240.0,
        "thickness": 0.01,
        "eMinRatio": 1e-6,
    },
    "ABS": {
        "name": "ABS",
        "youngsMod": 2.3e9,
        "poisson": 0.35,
        "massDensity": 1040.0,
        "thickness": 0.01,
        "eMinRatio": 1e-6,
    },
    "PETG CF": {
        "name": "PETG CF",
        "youngsMod": 4.8e9,
        "poisson": 0.33,
        "massDensity": 1290.0,
        "thickness": 0.01,
        "eMinRatio": 1e-6,
    },
}


def planeStressD0(poisson):
    scale = 1.0 / (1.0 - poisson * poisson)
    return scale * np.array(
        [
            [1.0, poisson, 0.0],
            [poisson, 1.0, 0.0],
            [0.0, 0.0, 0.5 * (1.0 - poisson)],
        ],
        dtype=np.float64,
    )


def buildUnitStiffness(mesh, matInfo):
    d0 = planeStressD0(matInfo["poisson"])
    nElems = mesh.numElems
    ke0All = np.zeros((nElems, 6, 6), dtype=np.float64)
    thick = matInfo["thickness"]

    for eIdx in range(nElems):
        n0, n1, n2 = mesh.triElements[eIdx]
        x1, y1 = mesh.nodeCoords[n0]
        x2, y2 = mesh.nodeCoords[n1]
        x3, y3 = mesh.nodeCoords[n2]
        area = mesh.elemAreas[eIdx]
        if area <= 1e-15:
            raise ValueError(f"Degenerate triangle at index {eIdx}")

        b1, b2, b3 = y2 - y3, y3 - y1, y1 - y2
        c1, c2, c3 = x3 - x2, x1 - x3, x2 - x1

        bMat = (1.0 / (2.0 * area)) * np.array(
            [
                [b1, 0.0, b2, 0.0, b3, 0.0],
                [0.0, c1, 0.0, c2, 0.0, c3],
                [c1, b1, c2, b2, c3, b3],
            ],
            dtype=np.float64,
        )
        ke0All[eIdx] = thick * area * (bMat.T @ d0 @ bMat)

    return ke0All


def buildGlobalStiffness(mesh, densities, matInfo, penal=3.0, ke0All=None):
    if ke0All is None:
        ke0All = buildUnitStiffness(mesh, matInfo)

    nElems = mesh.numElems
    e0 = matInfo["youngsMod"]
    eMin = e0 * matInfo["eMinRatio"]
    moduli = eMin + (np.asarray(densities, dtype=np.float64) ** penal) * (e0 - eMin)

    elemDofs = np.empty((nElems, 6), dtype=np.int64)
    elemDofs[:, 0::2] = 2 * mesh.triElements
    elemDofs[:, 1::2] = 2 * mesh.triElements + 1

    rows = np.repeat(elemDofs, 6, axis=1).ravel()
    cols = np.tile(elemDofs, (1, 6)).ravel()
    vals = (ke0All * moduli[:, None, None]).ravel()

    return coo_matrix((vals, (rows, cols)), shape=(mesh.numDofs, mesh.numDofs)).tocsc()


def solveFem(mesh, densities, matInfo, penal=3.0, ke0All=None):
    if ke0All is None:
        ke0All = buildUnitStiffness(mesh, matInfo)

    densArr = np.asarray(densities, dtype=np.float64)
    globalK = buildGlobalStiffness(mesh, densArr, matInfo, penal=penal, ke0All=ke0All)

    allDofs = np.arange(mesh.numDofs, dtype=np.int64)
    freeDofs = np.setdiff1d(allDofs, mesh.fixedDofs)

    dispField = np.zeros(mesh.numDofs, dtype=np.float64)
    dispField[freeDofs] = spsolve(
        globalK[freeDofs, :][:, freeDofs],
        mesh.forceVec[freeDofs],
    )

    compliance = float(mesh.forceVec @ dispField)
    e0 = matInfo["youngsMod"]
    eDiff = e0 * (1.0 - matInfo["eMinRatio"])

    strainEnergies = np.zeros(mesh.numElems, dtype=np.float64)
    sensitivities = np.zeros(mesh.numElems, dtype=np.float64)

    for eIdx in range(mesh.numElems):
        n0, n1, n2 = mesh.triElements[eIdx]
        dofs = np.array([2 * n0, 2 * n0 + 1, 2 * n1, 2 * n1 + 1, 2 * n2, 2 * n2 + 1])
        ue = dispField[dofs]
        ce = float(ue @ ke0All[eIdx] @ ue)
        strainEnergies[eIdx] = ce
        sensitivities[eIdx] = -penal * eDiff * (densArr[eIdx] ** (penal - 1.0)) * ce

    return {
        "dispField": dispField,
        "compliance": compliance,
        "sensitivities": sensitivities,
        "strainEnergies": strainEnergies,
    }
