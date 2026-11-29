import numpy as np


class SparseQubo:
    def __init__(
        self,
        numVars,
        linTerms,
        quadTerms,
        constOffset,
        isingH,
        isingJ,
        isingOffset,
        muVol,
        lamSmooth,
    ):
        self.numVars = numVars
        self.linTerms = linTerms
        self.quadTerms = quadTerms
        self.constOffset = constOffset
        self.isingH = isingH
        self.isingJ = isingJ
        self.isingOffset = isingOffset
        self.muVol = muVol
        self.lamSmooth = lamSmooth

    def evalQubo(self, bitStr):
        x = toBinaryVec(bitStr, self.numVars)
        e = float(self.constOffset + np.dot(self.linTerms, x))
        for (i, j), qVal in self.quadTerms.items():
            if x[i] and x[j]:
                e += qVal
        return e

    def evalIsing(self, bitStr):
        x = toBinaryVec(bitStr, self.numVars)
        z = 1.0 - 2.0 * x
        e = float(self.isingOffset + np.dot(self.isingH, z))
        for (i, j), jVal in self.isingJ.items():
            e += jVal * z[i] * z[j]
        return e


def toBinaryVec(bitStr, n):
    if isinstance(bitStr, str):
        arr = np.array([int(c) for c in bitStr], dtype=np.float64)
    else:
        arr = np.asarray(bitStr, dtype=np.float64)
    if arr.shape != (n,):
        raise ValueError(f"Expected length {n}, got {arr.shape}")
    return arr


def buildSparseQubo(mesh, sensitivities, muVol=0.5, lamSmooth=0.15):
    n = mesh.numElems
    sens = np.asarray(sensitivities, dtype=np.float64)
    maxAbs = float(np.max(np.abs(sens)))
    sNorm = sens / maxAbs if maxAbs > 1e-15 else np.zeros(n, dtype=np.float64)
    aNorm = mesh.elemAreas / max(1e-15, float(mesh.elemAreas.mean()))

    # Linear volume multiplier keeps quadratic couplings strictly on dual mesh edges (deg <= 3)
    degrees = mesh.dualAdj.sum(axis=1).astype(np.float64)
    linTerms = sNorm + muVol * aNorm + lamSmooth * degrees

    quadTerms = {}
    for i, j in mesh.dualEdges:
        quadTerms[(i, j)] = -2.0 * lamSmooth

    # Exact mapping x_i = (1 - z_i) / 2
    isingOffset = 0.5 * float(np.sum(linTerms)) + 0.25 * float(sum(quadTerms.values()))
    isingH = -0.5 * linTerms.copy()
    isingJ = {}
    for (i, j), qVal in quadTerms.items():
        isingJ[(i, j)] = 0.25 * qVal
        isingH[i] -= 0.25 * qVal
        isingH[j] -= 0.25 * qVal

    return SparseQubo(
        numVars=n,
        linTerms=linTerms,
        quadTerms=quadTerms,
        constOffset=0.0,
        isingH=isingH,
        isingJ=isingJ,
        isingOffset=isingOffset,
        muVol=muVol,
        lamSmooth=lamSmooth,
    )


def calibrateLagrangeQubo(
    mesh,
    sensitivities,
    volFrac=0.5,
    lamSmooth=0.15,
    bisectSteps=12,
    seed=42,
):
    lo, hi = 0.0, 2.0
    bestQubo = buildSparseQubo(mesh, sensitivities, muVol=0.5, lamSmooth=lamSmooth)
    bestErr = float("inf")

    for _ in range(bisectSteps):
        mid = 0.5 * (lo + hi)
        qubo = buildSparseQubo(mesh, sensitivities, muVol=mid, lamSmooth=lamSmooth)
        if mesh.numElems <= 14:
            solBits, _ = exactQuboSolve(qubo)
        else:
            solBits, _ = annealQubo(qubo, numReads=12, steps=400, seed=seed)
        x = toBinaryVec(solBits, mesh.numElems)
        vf = float(np.dot(x, mesh.elemAreas) / mesh.elemAreas.sum())
        err = abs(vf - volFrac)
        if err < bestErr:
            bestErr = err
            bestQubo = qubo
        if vf > volFrac:
            lo = mid
        else:
            hi = mid

    return bestQubo


def exactQuboSolve(qubo):
    n = qubo.numVars
    if n > 18:
        raise ValueError(f"Exact brute force limited to 18 qubits, got {n}")
    numStates = 1 << n
    ints = np.arange(numStates, dtype=np.uint32)
    bits = ((ints[:, None] >> np.arange(n, dtype=np.uint32)) & 1).astype(np.float64)
    energies = qubo.constOffset + bits @ qubo.linTerms
    for (i, j), qVal in qubo.quadTerms.items():
        energies += qVal * bits[:, i] * bits[:, j]

    bestIdx = int(np.argmin(energies))
    bestBits = "".join(str(int(b)) for b in bits[bestIdx])
    return bestBits, float(energies[bestIdx])


def energyBounds(qubo):
    n = qubo.numVars
    if n > 18:
        raise ValueError(f"Exact bounds limited to 18 qubits, got {n}")
    numStates = 1 << n
    ints = np.arange(numStates, dtype=np.uint32)
    bits = ((ints[:, None] >> np.arange(n, dtype=np.uint32)) & 1).astype(np.float64)
    energies = qubo.constOffset + bits @ qubo.linTerms
    for (i, j), qVal in qubo.quadTerms.items():
        energies += qVal * bits[:, i] * bits[:, j]
    return float(energies.min()), float(energies.max())


def calcApproxRatio(energy, eMin, eMax):
    span = eMax - eMin
    if span <= 1e-15:
        return 1.0
    return float(np.clip((eMax - energy) / span, 0.0, 1.0))


def annealQubo(qubo, numReads=40, steps=800, tStart=2.0, tEnd=0.01, seed=42):
    rng = np.random.default_rng(seed)
    n = qubo.numVars

    adjList = [[] for _ in range(n)]
    for (i, j), qVal in qubo.quadTerms.items():
        adjList[i].append((j, qVal))
        adjList[j].append((i, qVal))

    bestX = np.zeros(n, dtype=np.int8)
    bestE = float("inf")
    temps = np.geomspace(tStart, tEnd, steps)

    for _ in range(numReads):
        x = rng.integers(0, 2, size=n, dtype=np.int8)
        e = qubo.evalQubo(x)

        for temp in temps:
            idx = int(rng.integers(0, n))
            dx = 1 - 2 * int(x[idx])
            nbSum = sum(qVal * int(x[j]) for j, qVal in adjList[idx])
            deltaE = dx * (qubo.linTerms[idx] + nbSum)

            if deltaE <= 0.0 or rng.random() < np.exp(-deltaE / temp):
                x[idx] ^= 1
                e += deltaE
                if e < bestE:
                    bestE = e
                    bestX = x.copy()

    return "".join(str(int(b)) for b in bestX), float(bestE)
