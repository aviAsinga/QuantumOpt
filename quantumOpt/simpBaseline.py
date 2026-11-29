import numpy as np
from scipy.spatial.distance import cdist

from quantumOpt.femSolver import buildUnitStiffness, solveFem


def buildFilterWeights(centroids, filterRadius):
    dists = cdist(centroids, centroids)
    weights = np.maximum(0.0, filterRadius - dists)
    np.fill_diagonal(weights, np.maximum(np.diag(weights), 1e-12))
    return weights


def runSimp(
    mesh,
    matInfo,
    volFrac=0.5,
    filterRadius=None,
    penal=3.0,
    tol=1e-3,
    maxIter=80,
    rhoMin=1e-3,
):
    if not (0.05 <= volFrac <= 0.95):
        raise ValueError("volFrac must be between 0.05 and 0.95")

    nElems = mesh.numElems
    areas = mesh.elemAreas
    targetArea = volFrac * float(areas.sum())

    if filterRadius is None:
        charLen = float(np.sqrt(2.0 * areas.mean()))
        filterRadius = 1.5 * charLen

    weights = buildFilterWeights(mesh.elemCentroids, filterRadius)
    weightSums = weights.sum(axis=1)
    ke0All = buildUnitStiffness(mesh, matInfo)

    densities = np.full(nElems, volFrac, dtype=np.float64)
    compHistory = []
    converged = False
    moveLimit = 0.2

    for _ in range(maxIter):
        femOut = solveFem(mesh, densities, matInfo, penal=penal, ke0All=ke0All)
        compHistory.append(femOut["compliance"])

        filteredDc = (weights @ (densities * femOut["sensitivities"])) / (
            np.maximum(1e-3, densities) * weightSums
        )

        # Optimality Criteria bisection to enforce volume budget
        l1, l2 = 0.0, 1e9
        nextDens = densities.copy()
        while (l2 - l1) / max(1e-12, (l1 + l2)) > 1e-4:
            lMid = 0.5 * (l1 + l2)
            be = np.maximum(1e-12, -filteredDc / np.maximum(1e-15, lMid * areas))
            cand = np.maximum(
                rhoMin,
                np.maximum(
                    densities - moveLimit,
                    np.minimum(1.0, np.minimum(densities + moveLimit, densities * np.sqrt(be))),
                ),
            )
            if float(cand @ areas) > targetArea:
                l1 = lMid
            else:
                l2 = lMid
            nextDens = cand

        maxDiff = float(np.max(np.abs(nextDens - densities)))
        densities = nextDens
        if maxDiff < tol:
            converged = True
            break

    keepCount = max(1, int(round(volFrac * nElems)))
    topIdx = np.argsort(densities)[::-1][:keepCount]
    binaryMask = np.zeros(nElems, dtype=np.int8)
    binaryMask[topIdx] = 1

    finalFem = solveFem(mesh, densities, matInfo, penal=penal, ke0All=ke0All)
    binFem = solveFem(
        mesh,
        np.where(binaryMask > 0, 1.0, rhoMin),
        matInfo,
        penal=penal,
        ke0All=ke0All,
    )

    return {
        "densities": densities,
        "binaryMask": binaryMask,
        "compHistory": compHistory,
        "finalCompliance": finalFem["compliance"],
        "binaryCompliance": binFem["compliance"],
        "iterations": len(compHistory),
        "converged": converged,
    }
