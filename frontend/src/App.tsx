import { useEffect, useState } from "react";
import {
  Background,
  BackgroundVariant,
  Controls,
  MiniMap,
  ReactFlow,
} from "@xyflow/react";
import type { NodeTypes, EdgeTypes } from "@xyflow/react";
import { fetchTree } from "./lib/treeApi";
import { adaptTreeToFlow, selectTargaryenFamily } from "./lib/treeGraph";
import { layoutTreeGraph } from "./lib/treeLayout";
import type { TreeGraph } from "./lib/treeGraph";
import { PersonNode } from "./features/tree/PersonNode";
import { RelationshipEdge } from "./features/tree/RelationshipEdge";
import "./App.css";

const nodeTypes: NodeTypes = { person: PersonNode };
const edgeTypes: EdgeTypes = { smoothstep: RelationshipEdge };

type TreeState =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "empty" }
  | { status: "success"; graph: TreeGraph };

function App() {
  const [treeState, setTreeState] = useState<TreeState>({ status: "loading" });

  useEffect(() => {
    const controller = new AbortController();

    fetchTree(controller.signal)
      .then(async (tree) => {
        const familyTree = selectTargaryenFamily(tree);
        if (familyTree.nodes.length === 0) {
          setTreeState({ status: "empty" });
          return;
        }

        const graph = adaptTreeToFlow(familyTree);
        const laidOutGraph = await layoutTreeGraph(graph);
        if (!controller.signal.aborted) {
          setTreeState({ status: "success", graph: laidOutGraph });
        }
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;

        setTreeState({
          status: "error",
          message:
            error instanceof Error ? error.message : "An unknown error occurred",
        });
      });

    return () => controller.abort();
  }, []);

  return (
    <main className="tree-page">
      <header className="tree-header">
        <p className="wordmark">tapestry</p>
        <p className="motto">History, woven</p>
      </header>
      <section className="tree-content" aria-labelledby="tree-title">
        <div className="section-heading">
          <p className="eyebrow">House Targaryen</p>
          <h1 id="tree-title">Lineage</h1>
        </div>
        {treeState.status === "loading" && (
          <p className="tree-message" role="status">Loading family records…</p>
        )}
        {treeState.status === "error" && (
          <p className="tree-message tree-error" role="alert">
            Could not load family records: {treeState.message}
          </p>
        )}
        {treeState.status === "empty" && (
          <p className="tree-message" role="status">
            No family records are available yet.
          </p>
        )}
        {treeState.status === "success" && (
          <>
            <div className="tree-toolbar" role="status">
              <span>{treeState.graph.nodes.length} people</span>
              <span className="toolbar-divider" aria-hidden="true" />
              <span>{treeState.graph.edges.length} relationships</span>
              <span className="family-scope">Targaryens, spouses &amp; offspring</span>
              <div className="thread-key" aria-label="Relationship key">
                <span><i className="key-thread key-blood" />Bloodline</span>
                <span><i className="key-thread key-marriage" />Marriage</span>
                <span><i className="key-thread key-lover" />Lover</span>
              </div>
            </div>
            <div className="tree-canvas" aria-label="Interactive Targaryen family tree">
              <ReactFlow
                nodes={treeState.graph.nodes}
                edges={treeState.graph.edges}
                nodeTypes={nodeTypes}
                edgeTypes={edgeTypes}
                fitView
                fitViewOptions={{ padding: 0.12, minZoom: 0.5, maxZoom: 1 }}
                minZoom={0.15}
                maxZoom={1.5}
                nodesDraggable={false}
                nodesConnectable={false}
                elementsSelectable
                proOptions={{ hideAttribution: false }}
              >
                <Background
                  variant={BackgroundVariant.Dots}
                  gap={24}
                  size={1}
                  color="#9a8b70"
                />
                <MiniMap
                  pannable
                  zoomable
                  nodeColor="#8b3038"
                  maskColor="rgb(40 32 25 / 12%)"
                />
                <Controls showInteractive={false} />
              </ReactFlow>
            </div>
          </>
        )}
      </section>
    </main>
  );
}

export default App;