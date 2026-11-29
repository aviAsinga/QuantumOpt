import tempfile
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

from quantumOpt.benchmarkSuite import runNoiseSweep, runScalingSweep, welchTTest
from quantumOpt.explainerAnimations import (
    buildClassicalAnimationHtml,
    buildQuantumAnimationHtml,
)
from quantumOpt.femSolver import FILAMENT_MATERIALS, solveFem
from quantumOpt.meshBuilder import (
    buildCustomMesh,
    buildGridMesh,
    readGmshFile,
    saveGmshFile,
)
from quantumOpt.meshCompiler import (
    compileMeshAware,
    compileSabreDefault,
    extractHardwareGraph,
    loadIbmBackend,
)
from quantumOpt.quboModel import annealQubo, buildSparseQubo, calibrateLagrangeQubo
from quantumOpt.simpBaseline import runSimp
from quantumOpt.stlExporter import (
    buildExtrudedMeshGeometry,
    enforceConnectedTopology,
    estimatePhysicalPerformance,
    exportWatertightStl,
)

st.set_page_config(
    page_title="Quantum Structural Topology Simulator",
    layout="wide",
)

st.markdown(
    """
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
    <style>
      :root {
        --canvas: #ffffff;
        --surface: #fafafa;
        --ink: #171717;
        --body: #4d4d4d;
        --mute: #737373;
        --hairline: #e5e5e5;
        --accent: #0070f3;
        --sans: 'Inter', system-ui, sans-serif;
        --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      }
      html, body, .stApp, [class*="css"] {
        font-family: var(--sans) !important;
        background-color: var(--canvas);
        color: var(--ink);
      }
      section[data-testid="stSidebar"] {
        background-color: var(--surface);
        border-right: 1px solid var(--hairline);
      }
      .block-container {
        max-width: 1320px;
        padding-top: 1.8rem;
        padding-bottom: 3rem;
      }
      h1, h2, h3, h4 {
        font-family: var(--sans) !important;
        color: var(--ink);
        letter-spacing: -0.02em;
        font-weight: 600;
      }
      .tabBanner {
        background: var(--surface);
        border: 1px solid var(--hairline);
        border-left: 3px solid var(--ink);
        border-radius: 6px;
        padding: 11px 15px;
        margin-bottom: 18px;
        font-size: 13.5px;
        line-height: 1.55;
        color: var(--body);
      }
      div[data-testid="stMetric"] {
        background: var(--surface);
        border: 1px solid var(--hairline);
        border-radius: 8px;
        padding: 12px 14px;
      }
      div[data-testid="stMetricValue"] {
        font-family: var(--mono) !important;
        font-size: 1.3rem;
        color: var(--ink);
      }
      /* Refined buttons */
      div.stButton > button, div.stDownloadButton > button {
        font-family: var(--sans) !important;
        font-size: 13px !important;
        font-weight: 500 !important;
        border-radius: 6px !important;
        padding: 0.48rem 1rem !important;
        border: 1px solid #d4d4d8 !important;
        background-color: #ffffff !important;
        color: var(--ink) !important;
        transition: background-color 140ms ease, border-color 140ms ease, transform 120ms ease !important;
      }
      div.stButton > button:hover, div.stDownloadButton > button:hover {
        border-color: var(--ink) !important;
        background-color: #f4f4f5 !important;
      }
      div.stButton > button[kind="primary"], div.stDownloadButton > button[kind="primary"] {
        background-color: var(--ink) !important;
        color: #ffffff !important;
        border-color: var(--ink) !important;
      }
      div.stButton > button[kind="primary"]:hover, div.stDownloadButton > button[kind="primary"]:hover {
        background-color: #333333 !important;
        border-color: #333333 !important;
      }
      /* Refined sliders */
      div[data-baseweb="slider"] [role="slider"] {
        background-color: var(--ink) !important;
        border: 2px solid #ffffff !important;
        box-shadow: 0 0 0 1px var(--ink) !important;
        width: 15px !important;
        height: 15px !important;
      }
      div[data-baseweb="slider"] > div > div {
        height: 4px !important;
        border-radius: 2px !important;
      }
      div[data-testid="stTabs"] button[role="tab"] {
        font-family: var(--sans) !important;
        font-size: 13.5px;
        font-weight: 500;
        color: var(--body);
        padding: 8px 14px;
      }
      div[data-testid="stTabs"] button[aria-selected="true"] {
        color: var(--ink);
        border-bottom-color: var(--ink);
      }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def cachedBackend(backendName):
    return loadIbmBackend(backendName)


@st.cache_data
def cachedHeavyHexCoords(backendName):
    backend = cachedBackend(backendName)
    hwGraph, _, _ = extractHardwareGraph(backend)
    pos = nx.kamada_kawai_layout(hwGraph)
    return {int(k): (float(v[0]), float(v[1])) for k, v in pos.items()}


def add2DContextMount(fig, mesh, shapeChoice, supportEdge="left"):
    xMin, xMax = float(mesh.nodeCoords[:, 0].min()), float(mesh.nodeCoords[:, 0].max())
    yMin, yMax = float(mesh.nodeCoords[:, 1].min()), float(mesh.nodeCoords[:, 1].max())
    w = max(1e-6, xMax - xMin)
    h = max(1e-6, yMax - yMin)
    wallThick = 0.08 * w

    # Draw structural support mount matching the active preset
    if shapeChoice == "cantilever" or (shapeChoice == "custom" and supportEdge == "left"):
        fig.add_shape(
            type="rect",
            x0=xMin - wallThick, x1=xMin,
            y0=yMin - 0.14 * h, y1=yMax + 0.14 * h,
            fillcolor="#d4d4d8", line=dict(color="#52525b", width=1.4),
        )
        fig.add_annotation(
            x=xMin - 0.5 * wallThick, y=yMax + 0.18 * h,
            text="FIXED WALL", showarrow=False, font=dict(size=10, color="#52525b", family="Inter, sans-serif"),
        )
    elif shapeChoice == "mbbBridge":
        # Left symmetry guide wall + bottom right bridge pier triangle
        fig.add_shape(
            type="rect",
            x0=xMin - 0.6 * wallThick, x1=xMin,
            y0=yMin - 0.05 * h, y1=yMax + 0.08 * h,
            fillcolor="#e4e4e7", line=dict(color="#71717a", width=1.2, dash="dot"),
        )
        fig.add_trace(
            go.Scatter(
                x=[xMax - 0.06 * w, xMax + 0.06 * w, xMax, xMax - 0.06 * w],
                y=[yMin - 0.14 * h, yMin - 0.14 * h, yMin, yMin - 0.14 * h],
                fill="toself", fillcolor="#d4d4d8", line=dict(color="#52525b", width=1.4),
                mode="lines", name="Bridge Pier Support", hoverinfo="skip",
            )
        )
        fig.add_annotation(
            x=xMax, y=yMin - 0.20 * h,
            text="ROLLER PIER", showarrow=False, font=dict(size=10, color="#52525b", family="Inter, sans-serif"),
        )
    elif shapeChoice == "lBracket" or (shapeChoice == "custom" and supportEdge == "top"):
        topX = mesh.nodeCoords[mesh.fixedNodes, 0]
        fig.add_shape(
            type="rect",
            x0=float(topX.min()) - 0.06 * w, x1=float(topX.max()) + 0.06 * w,
            y0=yMax, y1=yMax + 0.12 * h,
            fillcolor="#d4d4d8", line=dict(color="#52525b", width=1.4),
        )
        fig.add_annotation(
            x=float(topX.mean()), y=yMax + 0.17 * h,
            text="OVERHEAD MOUNT", showarrow=False, font=dict(size=10, color="#52525b", family="Inter, sans-serif"),
        )
    elif shapeChoice == "custom" and supportEdge == "bottom":
        fig.add_shape(
            type="rect",
            x0=xMin - 0.05 * w, x1=xMax + 0.05 * w,
            y0=yMin - 0.12 * h, y1=yMin,
            fillcolor="#d4d4d8", line=dict(color="#52525b", width=1.4),
        )
    elif shapeChoice == "custom" and supportEdge == "both":
        for x0, x1 in ((xMin - wallThick, xMin), (xMax, xMax + wallThick)):
            fig.add_shape(
                type="rect", x0=x0, x1=x1, y0=yMin - 0.1 * h, y1=yMax + 0.1 * h,
                fillcolor="#d4d4d8", line=dict(color="#52525b", width=1.4),
            )

    # Clear downward load arrow at the applied load node
    for ln in mesh.loadNodes:
        lx, ly = float(mesh.nodeCoords[ln, 0]), float(mesh.nodeCoords[ln, 1])
        fig.add_annotation(
            x=lx, y=ly, ax=lx, ay=ly + 0.24 * h,
            xref="x", yref="y", axref="x", ayref="y",
            text="LOAD F", showarrow=True, arrowhead=2, arrowsize=1.3, arrowwidth=2.5,
            arrowcolor="#dc2626", font=dict(size=10.5, color="#dc2626", family="Inter, sans-serif"),
        )


def plotMesh2D(
    mesh,
    shapeChoice="cantilever",
    supportEdge="left",
    elemVals=None,
    titleText="2D Triangular Structural Mesh",
    showDual=True,
    palette="Blues",
):
    fig = go.Figure()
    vals = np.ones(mesh.numElems) if elemVals is None else np.asarray(elemVals, dtype=float)
    vMin, vMax = float(vals.min()), float(vals.max())
    span = max(1e-9, vMax - vMin)

    for eIdx, (n0, n1, n2) in enumerate(mesh.triElements):
        normVal = (vals[eIdx] - vMin) / span if vMax > vMin else vals[eIdx]
        alpha = float(np.clip(0.10 + 0.85 * normVal, 0.08, 0.95))
        fillCol = (
            f"rgba(0, 112, 243, {alpha:.2f})"
            if palette == "Blues"
            else f"rgba(13, 148, 136, {alpha:.2f})"
        )
        xs = [mesh.nodeCoords[n0, 0], mesh.nodeCoords[n1, 0], mesh.nodeCoords[n2, 0], mesh.nodeCoords[n0, 0]]
        ys = [mesh.nodeCoords[n0, 1], mesh.nodeCoords[n1, 1], mesh.nodeCoords[n2, 1], mesh.nodeCoords[n0, 1]]
        fig.add_trace(
            go.Scatter(
                x=xs, y=ys, fill="toself", fillcolor=fillCol,
                line=dict(color="rgba(23,23,23,0.34)", width=1),
                mode="lines", hoverinfo="text",
                text=f"Element {eIdx} | density {vals[eIdx]:.3f}",
                showlegend=False,
            )
        )

    if showDual:
        ex, ey = [], []
        for u, v in mesh.dualEdges:
            ex.extend([mesh.elemCentroids[u, 0], mesh.elemCentroids[v, 0], None])
            ey.extend([mesh.elemCentroids[u, 1], mesh.elemCentroids[v, 1], None])
        fig.add_trace(
            go.Scatter(
                x=ex, y=ey, mode="lines",
                line=dict(color="rgba(234, 88, 12, 0.72)", width=1.6, dash="dot"),
                name="Dual Graph (deg <= 3)",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=mesh.elemCentroids[:, 0], y=mesh.elemCentroids[:, 1],
                mode="markers", marker=dict(size=5, color="#ea580c"),
                name="Element Qubits",
            )
        )

    add2DContextMount(fig, mesh, shapeChoice, supportEdge=supportEdge)

    fig.update_layout(
        title=dict(text=titleText, font=dict(size=13.5, color="#171717", family="Inter, sans-serif")),
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        font=dict(family="Inter, sans-serif"),
        xaxis=dict(scaleanchor="y", scaleratio=1, showgrid=False, zeroline=False, showticklabels=False),
        yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        height=400,
        margin=dict(l=18, r=18, t=44, b=18),
        legend=dict(orientation="h", yanchor="bottom", y=-0.16, font=dict(size=10.5)),
    )
    return fig


def add3DContextBox(fig, x0, x1, y0, y1, z0, z1, label):
    vx = [x0, x1, x1, x0, x0, x1, x1, x0]
    vy = [y0, y0, y1, y1, y0, y0, y1, y1]
    vz = [z0, z0, z0, z0, z1, z1, z1, z1]
    fi = [0, 0, 4, 4, 0, 0, 1, 1, 2, 2, 3, 3]
    fj = [1, 2, 5, 6, 1, 5, 2, 6, 3, 7, 0, 4]
    fk = [2, 3, 6, 7, 5, 4, 6, 5, 7, 6, 4, 7]
    fig.add_trace(
        go.Mesh3d(
            x=vx, y=vy, z=vz, i=fi, j=fj, k=fk,
            color="#3f3f46", opacity=0.72, flatshading=True,
            name=label, showlegend=True, hoverinfo="skip",
        )
    )


def plot3DStructure(
    mesh,
    binaryMask,
    shapeChoice="cantilever",
    supportEdge="left",
    titleText="3D Structural Mesh",
    thicknessMm=14.0,
    scaleMm=100.0,
    solidColor="#0070f3",
    showEliminatedGhost=False,
):
    fig = go.Figure()

    if showEliminatedGhost:
        invMask = 1 - np.asarray(binaryMask, dtype=np.int8)
        if invMask.sum() > 0:
            ghost = buildExtrudedMeshGeometry(mesh, invMask, thicknessMm=thicknessMm, scaleMm=scaleMm)
            gv = ghost["verts"]
            fig.add_trace(
                go.Mesh3d(
                    x=gv[:, 0], y=gv[:, 1], z=gv[:, 2],
                    i=ghost["i"], j=ghost["j"], k=ghost["k"],
                    color="#d4d4d8", opacity=0.18, flatshading=True,
                    name="Eliminated Material", showlegend=True, hoverinfo="skip",
                )
            )

    geom = buildExtrudedMeshGeometry(mesh, binaryMask, thicknessMm=thicknessMm, scaleMm=scaleMm)
    v = geom["verts"]
    fig.add_trace(
        go.Mesh3d(
            x=v[:, 0], y=v[:, 1], z=v[:, 2],
            i=geom["i"], j=geom["j"], k=geom["k"],
            color=solidColor, opacity=0.96, flatshading=True,
            lighting=dict(ambient=0.58, diffuse=0.72, specular=0.22, roughness=0.55),
            lightposition=dict(x=120, y=140, z=220),
            name="Retained Solid", showlegend=True,
        )
    )

    nNodes = mesh.numNodes
    lx, ly, lz = [], [], []
    for u, w in geom["boundaryEdges"]:
        for a, b in ((u, w), (u + nNodes, w + nNodes), (u, u + nNodes)):
            lx.extend([v[a, 0], v[b, 0], None])
            ly.extend([v[a, 1], v[b, 1], None])
            lz.extend([v[a, 2], v[b, 2], None])
    fig.add_trace(
        go.Scatter3d(
            x=lx, y=ly, z=lz, mode="lines",
            line=dict(color="#171717", width=2.2),
            showlegend=False, hoverinfo="skip",
        )
    )

    # Add 3D structural mounting context (wall, pier, or overhead clamp)
    yMin3, yMax3 = float(v[:, 1].min()), float(v[:, 1].max())
    xMin3, xMax3 = float(v[:, 0].min()), float(v[:, 0].max())
    if shapeChoice == "cantilever" or (shapeChoice == "custom" and supportEdge == "left"):
        add3DContextBox(fig, xMin3 - 8.0, xMin3, yMin3 - 6.0, yMax3 + 6.0, -4.0, thicknessMm + 4.0, "Fixed Wall Mount")
    elif shapeChoice == "mbbBridge":
        add3DContextBox(fig, xMax3 - 6.0, xMax3 + 4.0, yMin3 - 8.0, yMin3, -2.0, thicknessMm + 2.0, "Bridge Pier Support")
    elif shapeChoice == "lBracket" or (shapeChoice == "custom" and supportEdge == "top"):
        topX3 = v[mesh.fixedNodes, 0]
        add3DContextBox(fig, float(topX3.min()) - 4.0, float(topX3.max()) + 4.0, yMax3, yMax3 + 8.0, -3.0, thicknessMm + 3.0, "Overhead Mount")

    fig.update_layout(
        title=dict(text=titleText, font=dict(size=13.5, color="#171717", family="Inter, sans-serif")),
        paper_bgcolor="#ffffff",
        font=dict(family="Inter, sans-serif"),
        height=405,
        margin=dict(l=8, r=8, t=42, b=8),
        scene=dict(
            aspectmode="data",
            bgcolor="#fafafa",
            xaxis=dict(title="X (mm)", showbackground=False, gridcolor="#e5e5e5"),
            yaxis=dict(title="Y (mm)", showbackground=False, gridcolor="#e5e5e5"),
            zaxis=dict(title="Z (mm)", showbackground=False, gridcolor="#e5e5e5"),
            camera=dict(eye=dict(x=1.45, y=-1.55, z=1.15)),
        ),
        legend=dict(orientation="h", yanchor="bottom", y=-0.05, font=dict(size=10.5)),
    )
    return fig


def plotHeavyHexOverlay(backendName, mesh, layoutMap, titleText):
    backend = cachedBackend(backendName)
    hwGraph, _, _ = extractHardwareGraph(backend)
    pos = cachedHeavyHexCoords(backendName)

    fig = go.Figure()
    hx, hy = [], []
    for u, v in hwGraph.edges():
        hx.extend([pos[u][0], pos[v][0], None])
        hy.extend([pos[u][1], pos[v][1], None])
    fig.add_trace(
        go.Scatter(
            x=hx, y=hy, mode="lines",
            line=dict(color="rgba(180,190,205,0.45)", width=1),
            hoverinfo="none", name="Heavy Hex Couplers",
        )
    )

    adjX, adjY, farX, farY = [], [], [], []
    for u, v in mesh.dualEdges:
        pu, pv = layoutMap[u], layoutMap[v]
        if hwGraph.has_edge(pu, pv):
            adjX.extend([pos[pu][0], pos[pv][0], None])
            adjY.extend([pos[pu][1], pos[pv][1], None])
        else:
            farX.extend([pos[pu][0], pos[pv][0], None])
            farY.extend([pos[pu][1], pos[pv][1], None])

    if adjX:
        fig.add_trace(
            go.Scatter(
                x=adjX, y=adjY, mode="lines",
                line=dict(color="#0d9488", width=3),
                name="Direct Coupler (0 SWAPs)",
            )
        )
    if farX:
        fig.add_trace(
            go.Scatter(
                x=farX, y=farY, mode="lines",
                line=dict(color="#dc2626", width=2, dash="dash"),
                name="Non Adjacent (Needs SWAP)",
            )
        )

    mappedPhys = set(layoutMap.values())
    unusedQ = [q for q in hwGraph.nodes if q not in mappedPhys]
    fig.add_trace(
        go.Scatter(
            x=[pos[q][0] for q in unusedQ], y=[pos[q][1] for q in unusedQ],
            mode="markers", marker=dict(size=6, color="rgba(160,170,185,0.55)"),
            hoverinfo="text", text=[f"Physical q{q} (unused)" for q in unusedQ],
            name="Unused Qubits",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=[pos[p][0] for p in layoutMap.values()], y=[pos[p][1] for p in layoutMap.values()],
            mode="markers+text",
            marker=dict(size=12, color="#0070f3", line=dict(color="white", width=1)),
            text=[str(l) for l in layoutMap.keys()],
            textposition="top center", textfont=dict(size=9, family="Inter, sans-serif"),
            hoverinfo="text", texttemplate="%{text}",
            name="Mapped Mesh Elements",
        )
    )

    fig.update_layout(
        title=dict(text=titleText, font=dict(size=13.5, color="#171717", family="Inter, sans-serif")),
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        font=dict(family="Inter, sans-serif"),
        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        yaxis=dict(showgrid=False, zeroline=False, showticklabels=False, scaleanchor="x"),
        height=430,
        margin=dict(l=10, r=10, t=42, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=-0.14, font=dict(size=10.5)),
    )
    return fig


baseElasticModel = FILAMENT_MATERIALS["PLA"]

st.title("Quantum Structural Topology Simulator")

with st.sidebar:
    st.header("Structure Setup")
    uploadedMsh = st.file_uploader(
        "Upload Custom Gmsh (.msh)",
        type=["msh"],
        help="Optional: import any 2D triangular ASCII .msh file generated externally in Gmsh.",
    )
    shapeChoice = st.selectbox(
        "Geometry Preset",
        ["cantilever", "mbbBridge", "lBracket", "custom"],
        format_func=lambda s: {
            "cantilever": "Cantilever",
            "mbbBridge": "MBB Bridge",
            "lBracket": "L Bracket",
            "custom": "Custom Geometry",
        }[s],
        help="Choose a standard structural benchmark or select Custom Geometry to design your own shape.",
    )
    gridX = st.slider(
        "Grid X Divisions",
        2, 10, 4,
        help="Number of horizontal grid columns. Each cell splits into 2 triangular elements (2 qubits).",
    )
    gridY = st.slider(
        "Grid Y Divisions",
        1, 6, 2,
        help="Number of vertical grid rows. Increasing Grid X or Grid Y increases structural detail and qubit count.",
    )

    supportEdge = "left"
    loadPos = "rightMid"
    customGridMask = None

    if shapeChoice == "custom":
        st.caption("Toggle cells below (True = solid, False = cutout):")
        defaultDf = pd.DataFrame(
            np.ones((gridY, gridX), dtype=bool),
            columns=[f"C{i}" for i in range(gridX)],
        )
        editedDf = st.data_editor(defaultDf, hide_index=True, width="stretch", key=f"customGrid_{gridX}_{gridY}")
        # Flip vertically so top row in editor corresponds to top Y of the physical structure
        customGridMask = np.flipud(editedDf.to_numpy(dtype=bool))
        supportEdge = st.selectbox(
            "Fixed Support Edge",
            ["left", "top", "bottom", "both"],
            format_func=lambda s: {"left": "Left Wall", "top": "Top Mount", "bottom": "Bottom Base", "both": "Left and Right Walls"}[s],
        )
        loadPos = st.selectbox(
            "Load Application Point",
            ["rightMid", "topCenter", "bottomCenter"],
            format_func=lambda s: {"rightMid": "Right Tip", "topCenter": "Top Center", "bottomCenter": "Bottom Center"}[s],
        )

    st.header("Optimization Controls")
    volFrac = st.slider(
        "Target Volume Fraction",
        0.25, 0.75, 0.50, 0.05,
        help="Target percentage of original material to retain (0.50 eliminates 50% of total volume).",
    )
    lamSmooth = st.slider(
        "Mesh Continuity Weight (lambda)",
        0.05, 0.50, 0.15, 0.05,
        help="Penalty weight on shared triangle edges discouraging disconnected islands and checkerboards.",
    )

    st.header("Quantum Processor")
    backendName = st.selectbox(
        "IBM Eagle 127q Backend",
        ["FakeBrisbane", "FakeSherbrooke"],
        help="127 qubit IBM Heavy Hex processor topology and calibration error profile.",
    )
    pLayers = st.slider(
        "QAOA Layers (p)",
        1, 4, 2,
        help="Number of alternating cost and mixer layers in the QAOA circuit. Higher p improves accuracy but deepens the circuit.",
    )

if uploadedMsh is not None:
    with tempfile.NamedTemporaryFile(delete=False, suffix=".msh") as tmp:
        tmp.write(uploadedMsh.getvalue())
        mesh = readGmshFile(tmp.name, shapeName="cantilever")
    meshSig = ("upload", uploadedMsh.name, mesh.numElems)
elif shapeChoice == "custom" and customGridMask is not None:
    if customGridMask.sum() == 0:
        st.error("Custom geometry needs at least one active cell.")
        st.stop()
    mesh = buildCustomMesh(customGridMask, supportEdge=supportEdge, loadPos=loadPos)
    meshSig = ("custom", customGridMask.tobytes(), supportEdge, loadPos)
else:
    mesh = buildGridMesh(shapeName=shapeChoice, gridX=gridX, gridY=gridY)
    meshSig = (shapeChoice, gridX, gridY, mesh.numElems)

if st.session_state.get("activeMeshSig") != meshSig:
    for key in ("simpRes", "compResults", "dfNoise", "calQubo", "stlBytes", "stlMask", "stlStats"):
        st.session_state.pop(key, None)
    st.session_state["activeMeshSig"] = meshSig

femInit = solveFem(mesh, np.ones(mesh.numElems), baseElasticModel)
qubo = buildSparseQubo(mesh, femInit["sensitivities"], muVol=0.5, lamSmooth=lamSmooth)

m1, m2, m3, m4 = st.columns(4)
m1.metric("Mesh Elements (Qubits)", mesh.numElems)
m2.metric("Dual Graph Edges (Rzz)", len(mesh.dualEdges))
m3.metric("Max Dual Degree", int(mesh.dualAdj.sum(axis=1).max()))
m4.metric("Baseline Compliance", f"{femInit['compliance']:.3e}")

tabOverview, tabMesh, tabCompiler, tabNoise, tab3D = st.tabs(
    [
        "1. Overview",
        "2. Mesh and Continuous Optimizer",
        "3. Quantum Compiler Comparison",
        "4. QAOA and Noise Benchmarks",
        "5. 3D Print Mesh and Estimates",
    ]
)

# ==================== TAB 1: OVERVIEW ====================
with tabOverview:
    st.markdown(
        '<div class="tabBanner">Structural Topology Optimization removes unnecessary material from a mechanical part while preserving stiffness under load. Use the two interactive step by step bench animations below to inspect how a classical FEM + SIMP solver compares to a gate based Mesh Aware QAOA processor.</div>',
        unsafe_allow_html=True,
    )

    st.subheader("Classical Structural Topology Optimization Loop")
    st.caption("Example: Cantilever Beam")
    components.html(buildClassicalAnimationHtml(), height=510, scrolling=False)

    st.subheader("Quantum Mesh Aware QAOA Optimization Loop")
    st.caption("Example: Cantilever Dual Mesh Compiled onto IBM Heavy Hex Qubits")
    components.html(buildQuantumAnimationHtml(), height=510, scrolling=False)

    st.divider()
    st.subheader("Pros, Cons, and Limitations of Both Optimizers")
    pc1, pc2 = st.columns(2)
    with pc1:
        st.markdown("**Classical Optimizer (FEM + SIMP)**")
        st.markdown(
            """
            * **Pros:** Very fast on laptops even for thousands of mesh elements; smooth density gradients produce clean, manufacturable shapes with minimal tuning.
            * **Cons:** Relaxes discrete on/off choices into continuous gray densities that must be thresholded back to binary, which can degrade final stiffness.
            * **Limitations:** Relies on local gradient descent, so complex multi load or non convex design spaces can get trapped in suboptimal local minima.
            """
        )
    with pc2:
        st.markdown("**Quantum Optimizer (Mesh Aware QAOA)**")
        st.markdown(
            """
            * **Pros:** Searches discrete binary topologies natively in superposition across all 2^N states; preserving degree <= 3 dual mesh sparsity aligns cleanly with IBM Heavy Hex hardware to cut SWAP overhead.
            * **Cons:** Requires classical outer loop updates for FEM sensitivities and variational angle tuning (COBYLA), and circuit depth still grows with QAOA layer count p.
            * **Limitations:** Current NISQ hardware suffers from two qubit gate noise and decoherence; exact classical simulation scales exponentially, requiring tensor network (MPS) approximations above 12 qubits.
            """
        )

# ==================== TAB 2: MESH AND CONTINUOUS OPTIMIZER ====================
with tabMesh:
    st.markdown(
        '<div class="tabBanner">Inspect the 2D triangular finite element mesh in its physical mounting context along with its degree 3 dual adjacency graph, then run the Continuous Density Optimizer (SIMP) to compare the Before and After 3D structures and total material eliminated.</div>',
        unsafe_allow_html=True,
    )

    c1, c2 = st.columns([1.05, 1.0])
    with c1:
        st.plotly_chart(
            plotMesh2D(mesh, shapeChoice=shapeChoice, supportEdge=supportEdge, titleText="2D Mesh in Physical Context and Dual Graph", showDual=True),
            width="stretch",
        )
        with tempfile.TemporaryDirectory() as td:
            mshOut = saveGmshFile(mesh, Path(td) / f"{shapeChoice}.msh")
            st.download_button(
                "Download Gmsh (.msh)",
                data=mshOut.read_bytes(),
                file_name=f"{shapeChoice}_{mesh.numElems}elem.msh",
                mime="text/plain",
            )

    with c2:
        st.subheader("Continuous Density Optimizer (SIMP)")
        if st.button("Run Continuous Density Optimizer", type="primary"):
            with st.status("Running Classical FEM and SIMP Optimization...", expanded=True) as status:
                st.write("Assembling global sparse stiffness matrix K...")
                st.write("Solving K U = F and applying sensitivity filter + OC bisection...")
                st.session_state["simpRes"] = runSimp(mesh, baseElasticModel, volFrac=volFrac, maxIter=60)
                status.update(label="SIMP Optimization Complete", state="complete", expanded=False)

        if "simpRes" in st.session_state:
            simpRes = st.session_state["simpRes"]
            st.plotly_chart(
                plotMesh2D(
                    mesh,
                    shapeChoice=shapeChoice,
                    supportEdge=supportEdge,
                    elemVals=simpRes["densities"],
                    titleText=f"Optimized Continuous Density (C = {simpRes['finalCompliance']:.3e})",
                    showDual=False,
                    palette="Greens",
                ),
                width="stretch",
            )
            st.line_chart(pd.DataFrame({"Compliance": simpRes["compHistory"]}), height=170)
        else:
            st.info("Click Run Continuous Density Optimizer to compute the classical baseline and 3D Before vs After view.")

    if "simpRes" in st.session_state:
        simpRes = st.session_state["simpRes"]
        cleanMask = enforceConnectedTopology(mesh, simpRes["binaryMask"])
        optFem = solveFem(mesh, np.where(cleanMask > 0, 1.0, 1e-3), baseElasticModel)
        perf = estimatePhysicalPerformance(mesh, cleanMask, femInit["compliance"], optFem["compliance"])

        st.divider()
        st.subheader("Before vs After 3D Material Analysis")
        s1, s2, s3 = st.columns(3)
        s1.metric("Total Material Eliminated", f"{perf['materialEliminatedPct']:.1f}%")
        s2.metric("Volume Retained", f"{perf['volumeRetainedPct']:.1f}%")
        s3.metric("Estimated Stiffness to Mass Gain", f"{perf['stiffnessToMassRatioGain']:.2f}x")

        vCol1, vCol2 = st.columns(2)
        with vCol1:
            st.plotly_chart(
                plot3DStructure(
                    mesh, np.ones(mesh.numElems, dtype=np.int8),
                    shapeChoice=shapeChoice, supportEdge=supportEdge,
                    titleText="Before: Original Solid 3D Mesh (100% Volume)",
                    solidColor="#94a3b8", showEliminatedGhost=False,
                ),
                width="stretch",
            )
        with vCol2:
            st.plotly_chart(
                plot3DStructure(
                    mesh, cleanMask,
                    shapeChoice=shapeChoice, supportEdge=supportEdge,
                    titleText=f"After: Optimized 3D Mesh ({perf['materialEliminatedPct']:.1f}% Eliminated)",
                    solidColor="#0070f3", showEliminatedGhost=True,
                ),
                width="stretch",
            )

# ==================== TAB 3: QUANTUM COMPILER COMPARISON ====================
with tabCompiler:
    st.markdown(
        '<div class="tabBanner">Compiles the sparse structural QAOA circuit onto IBM Eagle (127 qubit Heavy Hex topology) comparing our custom Mesh Aware Mapper + Vizing Edge Coloring against Qiskit default SabreLayout / LightSABRE. Green couplers run with 0 SWAPs; dashed red edges require SWAP routing.</div>',
        unsafe_allow_html=True,
    )

    backend = cachedBackend(backendName)
    if st.button("Compile and Compare on Heavy Hex", type="primary"):
        with st.status("Compiling QAOA Circuits on 127 Qubit Heavy Hex...", expanded=True) as status:
            st.write("Running Mesh Aware BFS + 2 opt placement and Vizing edge coloring...")
            resMesh = compileMeshAware(qubo, mesh, backend, pLayers=pLayers, seed=42)
            st.write("Running Qiskit default SabreLayout / LightSABRE (opt level 3)...")
            resSabre = compileSabreDefault(qubo, mesh, backend, pLayers=pLayers, seed=42)
            st.session_state["compResults"] = (resMesh, resSabre)
            status.update(label="Compilation Comparison Complete", state="complete", expanded=False)

    if "compResults" in st.session_state:
        resMesh, resSabre = st.session_state["compResults"]
        k1, k2, k3, k4 = st.columns(4)

        def fmtDelta(valA, valB):
            pct = (valA - valB) / max(1, valB) * 100.0
            direction = "lower" if pct <= 0 else "higher"
            return f"{abs(pct):.1f}% {direction} vs Sabre"

        k1.metric("Circuit Depth (Mesh Aware)", resMesh["depth"], fmtDelta(resMesh["depth"], resSabre["depth"]))
        k2.metric("2 Qubit Gates", resMesh["twoQubitGates"], fmtDelta(resMesh["twoQubitGates"], resSabre["twoQubitGates"]))
        k3.metric("Inferred SWAPs", resMesh["swapCount"], fmtDelta(resMesh["swapCount"], resSabre["swapCount"]))
        k4.metric("Mean Edge Hops", f"{resMesh['meanEdgeHops']:.2f}", f"Sabre: {resSabre['meanEdgeHops']:.2f}")

        oc1, oc2 = st.columns(2)
        with oc1:
            st.plotly_chart(
                plotHeavyHexOverlay(backendName, mesh, resMesh["layoutMap"], "Mesh Aware Heavy Hex Embedding"),
                width="stretch",
            )
        with oc2:
            st.plotly_chart(
                plotHeavyHexOverlay(backendName, mesh, resSabre["layoutMap"], "Default SabreLayout Embedding"),
                width="stretch",
            )

    st.divider()
    st.subheader("Tier 1 Compilation Scaling Sweep (8 to 100 Qubits)")
    sweepTrials = st.slider(
        "Trials per Mesh Size",
        2, 10, 3,
        help="Number of randomized transpilation seeds averaged per mesh size to measure statistical consistency.",
    )
    if st.button("Run Tier 1 Scaling Benchmark"):
        grids = [(2, 2), (4, 2), (4, 3), (5, 4), (6, 5), (8, 5), (10, 5)]
        sweepShape = shapeChoice if shapeChoice != "custom" else "cantilever"
        with st.status("Running Tier 1 Scaling Benchmark (8 to 100 Qubits)...", expanded=True) as status:
            st.write(f"Transpiling {len(grids)} mesh sizes x {sweepTrials} trials on {backendName}...")
            st.session_state["dfScale"] = runScalingSweep(
                grids, shapeName=sweepShape, backend=backend, matInfo=baseElasticModel, pLayers=pLayers, trials=sweepTrials
            )
            status.update(label="Tier 1 Scaling Benchmark Complete", state="complete", expanded=False)

    if "dfScale" in st.session_state:
        dfScale = st.session_state["dfScale"]
        summary = dfScale.groupby(["numQubits", "method"])[["depth", "twoQubitGates", "swapCount"]].mean().reset_index()
        pCol1, pCol2 = st.columns(2)
        for col, metricKey, label in [
            (pCol1, "depth", "Mean Circuit Depth"),
            (pCol2, "twoQubitGates", "Mean 2 Qubit Gate Count"),
        ]:
            fig = go.Figure()
            for method in summary["method"].unique():
                sub = summary[summary["method"] == method]
                fig.add_trace(go.Scatter(x=sub["numQubits"], y=sub[metricKey], mode="lines+markers", name=method))
            fig.update_layout(
                title=dict(text=label, font=dict(size=13.5, family="Inter, sans-serif")),
                paper_bgcolor="#ffffff",
                plot_bgcolor="#fafafa",
                font=dict(family="Inter, sans-serif"),
                xaxis_title="Mesh Elements (Qubits)",
                yaxis_title=label,
                height=340,
            )
            col.plotly_chart(fig, width="stretch")

        st.dataframe(dfScale, width="stretch")
        st.download_button("Download Scaling CSV", dfScale.to_csv(index=False), "tier1Scaling.csv", "text/csv")

# ==================== TAB 4: QAOA AND NOISE BENCHMARKS ====================
with tabNoise:
    simEngineLabel = (
        "Exact Statevector / Density Aer Simulator (<= 12 qubits)"
        if mesh.numElems <= 12
        else f"Matrix Product State (MPS) Tensor Network Aer Simulator ({mesh.numElems} qubits)"
    )
    st.markdown(
        f'<div class="tabBanner">Simulates QAOA variational optimization under Noiseless and IBM Calibration Noise conditions and evaluates Approximation Ratios with a Welch two sample t test (alpha = 0.05). <b>Active Simulation Engine:</b> {simEngineLabel}.</div>',
        unsafe_allow_html=True,
    )

    t2Trials = st.slider(
        "Independent Stochastic Trials",
        2, 15, 4,
        help="Number of independent random initial angles and sampling seeds per method.",
    )
    t2Shots = st.select_slider(
        "Measurement Shots",
        options=[256, 512, 1024, 2048],
        value=512 if mesh.numElems > 12 else 1024,
        help="Number of quantum measurement samples drawn per circuit evaluation.",
    )
    if st.button("Run Tier 2 QAOA and Noise Benchmark", type="primary"):
        with st.status(f"Running QAOA and IBM Noise Benchmark ({mesh.numElems} Qubits)...", expanded=True) as status:
            st.write("Calibrating sparse Lagrange dual QUBO via bisection...")
            calQubo = calibrateLagrangeQubo(mesh, femInit["sensitivities"], volFrac=volFrac, lamSmooth=lamSmooth)
            st.write(f"Executing {t2Trials} trials on {simEngineLabel}...")
            st.session_state["dfNoise"] = runNoiseSweep(
                calQubo,
                mesh,
                cachedBackend(backendName),
                pLayers=1,
                trials=t2Trials,
                shots=t2Shots,
                maxIter=15 if mesh.numElems > 12 else 20,
            )
            st.session_state["calQubo"] = calQubo
            status.update(label="QAOA Noise Benchmark Complete", state="complete", expanded=False)

    if "dfNoise" in st.session_state:
        dfNoise = st.session_state["dfNoise"]
        refType = dfNoise.attrs.get("referenceType", "Exact")
        st.caption(f"Approximation Ratio Reference Optimum: {refType}")
        st.dataframe(
            dfNoise.groupby(["method", "regime"])[["expectedAR", "bestAR", "depth", "twoQubitGates"]].agg(["mean", "std"]),
            width="stretch",
        )
        noisyOnly = dfNoise[dfNoise["regime"] == "IBM Noise Model"]
        tRes = welchTTest(noisyOnly, metricName="expectedAR")
        sigLabel = "Statistically Significant (alpha = 0.05)" if tRes["significant"] else "Not Significant Yet (increase trials)"
        st.markdown(
            f"**Welch Two Sample t test (IBM Noise Model, Expected Approximation Ratio):** "
            f"Mesh Aware = `{tRes['meanA']:.4f} +/- {tRes['stdA']:.4f}` vs "
            f"SabreLayout = `{tRes['meanB']:.4f} +/- {tRes['stdB']:.4f}` | "
            f"`t = {tRes['tStat']:.3f}`, `p = {tRes['pValue']:.4f}` ({sigLabel})"
        )
        st.download_button("Download Tier 2 Noise CSV", dfNoise.to_csv(index=False), "tier2QaoaNoise.csv", "text/csv")

# ==================== TAB 5: 3D PRINT MESH AND ESTIMATES ====================
with tab3D:
    st.markdown(
        '<div class="tabBanner">Builds a connected, watertight 3D mesh ready for 3D printing (.stl). Compare the Original 3D Structure directly next to the Final 3D Printed Mesh and review analytical stiffness and material estimates.</div>',
        unsafe_allow_html=True,
    )

    ctrl1, ctrl2, ctrl3, ctrl4 = st.columns([1.4, 1.0, 1.0, 1.0])
    with ctrl1:
        designSource = st.selectbox(
            "Topology Source",
            ["Classical SIMP (Connected 3D)", "Simulated Annealing (Connected QUBO)", "Best QAOA (from Tab 4)"],
        )
    with ctrl2:
        scaleMm = st.number_input("Model Width (mm)", min_value=20.0, max_value=250.0, value=100.0, step=10.0)
    with ctrl3:
        thicknessMm = st.number_input("Extrusion Thickness (mm)", min_value=4.0, max_value=50.0, value=14.0, step=2.0)
    with ctrl4:
        st.write("")
        st.write("")
        genClicked = st.button("Build Mesh", type="primary", width="stretch")

    if genClicked or "stlMask" not in st.session_state:
        with st.status("Building Connected 3D Mesh and Watertight STL...", expanded=False) as status:
            if designSource == "Classical SIMP (Connected 3D)":
                simpTmp = runSimp(mesh, baseElasticModel, volFrac=volFrac, maxIter=50)
                rawMask = simpTmp["binaryMask"]
            elif designSource == "Best QAOA (from Tab 4)" and "dfNoise" in st.session_state:
                dfNoise = st.session_state["dfNoise"]
                qRows = dfNoise[dfNoise["method"] == "Mesh Aware"].sort_values("bestAR", ascending=False)
                bits = qRows.iloc[0]["bestBitstring"]
                rawMask = np.array([int(c) for c in bits], dtype=np.int8)
            else:
                calQ = calibrateLagrangeQubo(mesh, femInit["sensitivities"], volFrac=volFrac, lamSmooth=lamSmooth)
                bits, _ = annealQubo(calQ, numReads=30, steps=600)
                rawMask = np.array([int(c) for c in bits], dtype=np.int8)

            finalMask = enforceConnectedTopology(mesh, rawMask)
            optFem = solveFem(mesh, np.where(finalMask > 0, 1.0, 1e-3), baseElasticModel)
            est = estimatePhysicalPerformance(mesh, finalMask, femInit["compliance"], optFem["compliance"])

            with tempfile.TemporaryDirectory() as td:
                stlFile = exportWatertightStl(
                    mesh, finalMask, thicknessMm=thicknessMm, scaleMm=scaleMm, outPath=Path(td) / "design.stl"
                )
                st.session_state["stlBytes"] = stlFile.read_bytes()
                st.session_state["stlMask"] = finalMask
                st.session_state["stlStats"] = est
            status.update(label="3D Mesh Ready", state="complete", expanded=False)

    if "stlMask" in st.session_state:
        finalMask = st.session_state["stlMask"]
        est = st.session_state["stlStats"]

        e1, e2, e3, e4 = st.columns(4)
        e1.metric("Estimated Material Eliminated", f"{est['materialEliminatedPct']:.1f}%")
        e2.metric("Volume Retained", f"{est['volumeRetainedPct']:.1f}%")
        e3.metric("Estimated Stiffness to Mass Gain", f"{est['stiffnessToMassRatioGain']:.2f}x")
        e4.metric("Estimated Deflection Ratio", f"{est['estimatedDeflectionRatio']:.2f}x")

        v1, v2 = st.columns(2)
        with v1:
            st.plotly_chart(
                plot3DStructure(
                    mesh, np.ones(mesh.numElems, dtype=np.int8),
                    shapeChoice=shapeChoice, supportEdge=supportEdge,
                    titleText="Original 3D Structure (Solid Baseline)",
                    thicknessMm=thicknessMm, scaleMm=scaleMm,
                    solidColor="#94a3b8", showEliminatedGhost=False,
                ),
                width="stretch",
            )
        with v2:
            st.plotly_chart(
                plot3DStructure(
                    mesh, finalMask,
                    shapeChoice=shapeChoice, supportEdge=supportEdge,
                    titleText="Final 3D Printed Mesh (Exportable Solid)",
                    thicknessMm=thicknessMm, scaleMm=scaleMm,
                    solidColor="#0070f3", showEliminatedGhost=True,
                ),
                width="stretch",
            )

        st.download_button(
            "Download STL",
            data=st.session_state["stlBytes"],
            file_name=f"{shapeChoice}_{mesh.numElems}elem.stl",
            mime="application/octet-stream",
            type="primary",
        )
