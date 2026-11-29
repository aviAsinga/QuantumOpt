from collections import defaultdict
from pathlib import Path

import meshio
import networkx as nx
import numpy as np


class StructMesh:
    def __init__(
        self,
        nodeCoords,
        triElements,
        fixedNodes,
        fixedDofs,
        loadNodes,
        forceVec,
        elemCentroids,
        elemAreas,
        hyperEdges,
        dualAdj,
        shapeName="cantilever",
    ):
        self.nodeCoords = nodeCoords
        self.triElements = triElements
        self.fixedNodes = fixedNodes
        self.fixedDofs = fixedDofs
        self.loadNodes = loadNodes
        self.forceVec = forceVec
        self.elemCentroids = elemCentroids
        self.elemAreas = elemAreas
        self.hyperEdges = hyperEdges
        self.dualAdj = dualAdj
        self.shapeName = shapeName

    @property
    def numNodes(self):
        return int(self.nodeCoords.shape[0])

    @property
    def numElems(self):
        return int(self.triElements.shape[0])

    @property
    def numDofs(self):
        return 2 * self.numNodes

    @property
    def dualEdges(self):
        rows, cols = np.where(np.triu(self.dualAdj, k=1) > 0)
        return [(int(i), int(j)) for i, j in zip(rows, cols)]

    def dualGraph(self):
        g = nx.Graph()
        for eIdx in range(self.numElems):
            g.add_node(
                eIdx,
                pos=(float(self.elemCentroids[eIdx, 0]), float(self.elemCentroids[eIdx, 1])),
                area=float(self.elemAreas[eIdx]),
                hyperEdge=self.hyperEdges[eIdx],
            )
        for u, v in self.dualEdges:
            g.add_edge(u, v)
        return g


def calcCentroidsAndAreas(nodeCoords, triElements):
    pts = nodeCoords[triElements]
    centroids = pts.mean(axis=1)
    x1, y1 = pts[:, 0, 0], pts[:, 0, 1]
    x2, y2 = pts[:, 1, 0], pts[:, 1, 1]
    x3, y3 = pts[:, 2, 0], pts[:, 2, 1]
    areas = 0.5 * np.abs(x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
    return centroids.astype(np.float64), areas.astype(np.float64)


def calcDualAdjacency(triElements):
    nElems = triElements.shape[0]
    adj = np.zeros((nElems, nElems), dtype=np.int8)
    edgeMap = defaultdict(list)

    for eIdx, (n0, n1, n2) in enumerate(triElements):
        for a, b in ((int(n0), int(n1)), (int(n1), int(n2)), (int(n2), int(n0))):
            key = (a, b) if a < b else (b, a)
            edgeMap[key].append(eIdx)

    for shared in edgeMap.values():
        if len(shared) == 2:
            i, j = shared
            adj[i, j] = 1
            adj[j, i] = 1
        elif len(shared) > 2:
            for aIdx in range(len(shared)):
                for bIdx in range(aIdx + 1, len(shared)):
                    i, j = shared[aIdx], shared[bIdx]
                    adj[i, j] = 1
                    adj[j, i] = 1

    return adj


def assignBoundaryConditions(nodeCoords, shapeName, loadForce):
    nNodes = nodeCoords.shape[0]
    x = nodeCoords[:, 0]
    y = nodeCoords[:, 1]
    xMin, xMax = float(x.min()), float(x.max())
    yMin, yMax = float(y.min()), float(y.max())
    tolX = max(1e-6, 1e-4 * (xMax - xMin))
    tolY = max(1e-6, 1e-4 * (yMax - yMin))

    forceVec = np.zeros(2 * nNodes, dtype=np.float64)

    if shapeName == "cantilever":
        fixedNodes = np.where(np.isclose(x, xMin, atol=tolX))[0]
        fixedDofs = np.sort(np.concatenate([2 * fixedNodes, 2 * fixedNodes + 1]))
        rightNodes = np.where(np.isclose(x, xMax, atol=tolX))[0]
        yMid = 0.5 * (yMin + yMax)
        loadNode = rightNodes[int(np.argmin(np.abs(y[rightNodes] - yMid)))]
        loadNodes = np.array([loadNode], dtype=np.int64)
        forceVec[2 * loadNode + 1] = loadForce

    elif shapeName == "mbbBridge":
        # Half symmetry MBB: left edge fixed in X, bottom right roller in Y, load at top left
        leftNodes = np.where(np.isclose(x, xMin, atol=tolX))[0]
        rightNodes = np.where(np.isclose(x, xMax, atol=tolX))[0]
        brNode = rightNodes[int(np.argmin(np.abs(y[rightNodes] - yMin)))]
        fixedNodes = np.unique(np.append(leftNodes, brNode))
        fixedDofs = np.sort(np.unique(np.concatenate([2 * leftNodes, [2 * brNode + 1]])))
        tlNode = leftNodes[int(np.argmax(y[leftNodes]))]
        loadNodes = np.array([tlNode], dtype=np.int64)
        forceVec[2 * tlNode + 1] = loadForce

    elif shapeName == "lBracket":
        topNodes = np.where(np.isclose(y, yMax, atol=tolY))[0]
        fixedNodes = topNodes
        fixedDofs = np.sort(np.concatenate([2 * topNodes, 2 * topNodes + 1]))
        rightNodes = np.where(np.isclose(x, xMax, atol=tolX))[0]
        yTipMid = 0.5 * (y[rightNodes].min() + y[rightNodes].max())
        loadNode = rightNodes[int(np.argmin(np.abs(y[rightNodes] - yTipMid)))]
        loadNodes = np.array([loadNode], dtype=np.int64)
        forceVec[2 * loadNode + 1] = loadForce

    elif shapeName == "custom":
        # Default fallback for custom shapes uses left fixed edge and right mid load
        fixedNodes = np.where(np.isclose(x, xMin, atol=tolX))[0]
        fixedDofs = np.sort(np.concatenate([2 * fixedNodes, 2 * fixedNodes + 1]))
        rightNodes = np.where(np.isclose(x, xMax, atol=tolX))[0]
        yMid = 0.5 * (yMin + yMax)
        loadNode = rightNodes[int(np.argmin(np.abs(y[rightNodes] - yMid)))]
        loadNodes = np.array([loadNode], dtype=np.int64)
        forceVec[2 * loadNode + 1] = loadForce

    else:
        raise ValueError(f"Unknown shape: {shapeName}")

    return (
        fixedNodes.astype(np.int64),
        fixedDofs.astype(np.int64),
        loadNodes.astype(np.int64),
        forceVec,
    )


def assembleStructMesh(nodeCoords, triElements, shapeName="cantilever", loadForce=-100.0):
    nodeCoords = np.asarray(nodeCoords, dtype=np.float64)[:, :2]
    triElements = np.asarray(triElements, dtype=np.int64)

    # Enforce CCW triangle orientation so element Jacobians stay positive
    oriented = triElements.copy()
    pts = nodeCoords[oriented]
    signedArea2 = (
        (pts[:, 1, 0] - pts[:, 0, 0]) * (pts[:, 2, 1] - pts[:, 0, 1])
        - (pts[:, 2, 0] - pts[:, 0, 0]) * (pts[:, 1, 1] - pts[:, 0, 1])
    )
    flipped = signedArea2 < 0
    oriented[flipped, 1], oriented[flipped, 2] = (
        triElements[flipped, 2],
        triElements[flipped, 1],
    )

    elemCentroids, elemAreas = calcCentroidsAndAreas(nodeCoords, oriented)
    hyperEdges = [(int(a), int(b), int(c)) for a, b, c in oriented]
    dualAdj = calcDualAdjacency(oriented)
    fixedNodes, fixedDofs, loadNodes, forceVec = assignBoundaryConditions(
        nodeCoords, shapeName, loadForce
    )

    return StructMesh(
        nodeCoords=nodeCoords,
        triElements=oriented,
        fixedNodes=fixedNodes,
        fixedDofs=fixedDofs,
        loadNodes=loadNodes,
        forceVec=forceVec,
        elemCentroids=elemCentroids,
        elemAreas=elemAreas,
        hyperEdges=hyperEdges,
        dualAdj=dualAdj,
        shapeName=shapeName,
    )


def buildGridMesh(
    shapeName="cantilever",
    gridX=4,
    gridY=2,
    spanW=2.0,
    spanH=1.0,
    loadForce=-100.0,
):
    if gridX < 1 or gridY < 1:
        raise ValueError("gridX and gridY must be at least 1")

    xs = np.linspace(0.0, spanW, gridX + 1)
    ys = np.linspace(0.0, spanH, gridY + 1)
    gx, gy = np.meshgrid(xs, ys)
    allNodes = np.column_stack([gx.ravel(), gy.ravel()])

    def nodeIdx(ix, iy):
        return iy * (gridX + 1) + ix

    rawTris = []
    cutX = max(1, int(round(0.45 * gridX)))
    cutY = max(1, int(round(0.45 * gridY)))

    for iy in range(gridY):
        for ix in range(gridX):
            if shapeName == "lBracket" and ix >= cutX and iy >= cutY:
                continue
            n00 = nodeIdx(ix, iy)
            n10 = nodeIdx(ix + 1, iy)
            n01 = nodeIdx(ix, iy + 1)
            n11 = nodeIdx(ix + 1, iy + 1)
            if (ix + iy) % 2 == 0:
                rawTris.append((n00, n10, n11))
                rawTris.append((n00, n11, n01))
            else:
                rawTris.append((n00, n10, n01))
                rawTris.append((n10, n11, n01))

    triArr = np.array(rawTris, dtype=np.int64)
    usedNodes = np.unique(triArr)
    remap = np.full(allNodes.shape[0], -1, dtype=np.int64)
    remap[usedNodes] = np.arange(len(usedNodes), dtype=np.int64)

    return assembleStructMesh(
        allNodes[usedNodes],
        remap[triArr],
        shapeName=shapeName,
        loadForce=loadForce,
    )


def buildCustomMesh(
    activeGrid,
    spanW=2.0,
    spanH=1.0,
    supportEdge="left",
    loadPos="rightMid",
    loadForce=-100.0,
):
    gridArr = np.asarray(activeGrid, dtype=bool)
    gridY, gridX = gridArr.shape
    if gridArr.sum() == 0:
        raise ValueError("Custom geometry must have at least one active cell")

    xs = np.linspace(0.0, spanW, gridX + 1)
    ys = np.linspace(0.0, spanH, gridY + 1)
    gx, gy = np.meshgrid(xs, ys)
    allNodes = np.column_stack([gx.ravel(), gy.ravel()])

    def nodeIdx(ix, iy):
        return iy * (gridX + 1) + ix

    rawTris = []
    for iy in range(gridY):
        for ix in range(gridX):
            if not gridArr[iy, ix]:
                continue
            n00 = nodeIdx(ix, iy)
            n10 = nodeIdx(ix + 1, iy)
            n01 = nodeIdx(ix, iy + 1)
            n11 = nodeIdx(ix + 1, iy + 1)
            if (ix + iy) % 2 == 0:
                rawTris.append((n00, n10, n11))
                rawTris.append((n00, n11, n01))
            else:
                rawTris.append((n00, n10, n01))
                rawTris.append((n10, n11, n01))

    triArr = np.array(rawTris, dtype=np.int64)
    usedNodes = np.unique(triArr)
    remap = np.full(allNodes.shape[0], -1, dtype=np.int64)
    remap[usedNodes] = np.arange(len(usedNodes), dtype=np.int64)

    mesh = assembleStructMesh(
        allNodes[usedNodes],
        remap[triArr],
        shapeName="custom",
        loadForce=loadForce,
    )

    # Override boundary conditions based on user custom support and load settings
    x = mesh.nodeCoords[:, 0]
    y = mesh.nodeCoords[:, 1]
    xMin, xMax = float(x.min()), float(x.max())
    yMin, yMax = float(y.min()), float(y.max())
    tolX = max(1e-6, 1e-4 * (xMax - xMin))
    tolY = max(1e-6, 1e-4 * (yMax - yMin))

    if supportEdge == "left":
        fixedNodes = np.where(np.isclose(x, xMin, atol=tolX))[0]
    elif supportEdge == "top":
        fixedNodes = np.where(np.isclose(y, yMax, atol=tolY))[0]
    elif supportEdge == "bottom":
        fixedNodes = np.where(np.isclose(y, yMin, atol=tolY))[0]
    else:
        leftN = np.where(np.isclose(x, xMin, atol=tolX))[0]
        rightN = np.where(np.isclose(x, xMax, atol=tolX))[0]
        fixedNodes = np.unique(np.concatenate([leftN, rightN]))

    mesh.fixedNodes = fixedNodes.astype(np.int64)
    mesh.fixedDofs = np.sort(np.concatenate([2 * fixedNodes, 2 * fixedNodes + 1])).astype(np.int64)

    forceVec = np.zeros(mesh.numDofs, dtype=np.float64)
    if loadPos == "rightMid":
        cand = np.where(np.isclose(x, xMax, atol=tolX))[0]
        loadNode = cand[int(np.argmin(np.abs(y[cand] - 0.5 * (yMin + yMax))))]
    elif loadPos == "topCenter":
        cand = np.where(np.isclose(y, yMax, atol=tolY))[0]
        loadNode = cand[int(np.argmin(np.abs(x[cand] - 0.5 * (xMin + xMax))))]
    else:
        cand = np.where(np.isclose(y, yMin, atol=tolY))[0]
        loadNode = cand[int(np.argmin(np.abs(x[cand] - 0.5 * (xMin + xMax))))]

    mesh.loadNodes = np.array([loadNode], dtype=np.int64)
    forceVec[2 * loadNode + 1] = loadForce
    mesh.forceVec = forceVec
    return mesh


def saveGmshFile(mesh, outPath):
    target = Path(outPath)
    target.parent.mkdir(parents=True, exist_ok=True)
    pts3d = np.column_stack([mesh.nodeCoords, np.zeros(mesh.numNodes, dtype=np.float64)])
    m = meshio.Mesh(points=pts3d, cells=[("triangle", mesh.triElements)])
    m.write(target, file_format="gmsh22", binary=False)
    return target


def readGmshFile(inPath, shapeName="cantilever", loadForce=-100.0):
    raw = meshio.read(Path(inPath))
    if "triangle" not in raw.cells_dict:
        raise ValueError("Mesh file has no triangle cells")
    return assembleStructMesh(
        raw.points[:, :2],
        raw.cells_dict["triangle"],
        shapeName=shapeName,
        loadForce=loadForce,
    )
