import type {
  PersonFlowNode,
  RelationshipFlowEdge,
  TreeResponse,
} from "../types/tree";

export interface TreeGraph {
  nodes: PersonFlowNode[];
  edges: RelationshipFlowEdge[];
}

export function selectTargaryenFamily(tree: TreeResponse): TreeResponse {
  const lineageIds = new Set(
    tree.nodes
      .filter((person) => /\bTargaryen$/i.test(person.name.trim()))
      .map((person) => person.id),
  );
  const includedIds = new Set(lineageIds);
  const familyEdges = tree.edges.filter(
    (edge) => edge.type === "parent_child" || edge.type === "marriage",
  );

  let changed = true;
  while (changed) {
    changed = false;

    for (const edge of familyEdges) {
      const sourceInLineage = lineageIds.has(edge.source_id);
      const targetInLineage = lineageIds.has(edge.target_id);
      const sourceIncluded = includedIds.has(edge.source_id);
      const targetIncluded = includedIds.has(edge.target_id);

      if (edge.type === "marriage" && (sourceInLineage || targetInLineage)) {
        includedIds.add(edge.source_id);
        includedIds.add(edge.target_id);
        if (!sourceIncluded || !targetIncluded) changed = true;
      } else if (edge.type === "parent_child" && sourceInLineage && !targetInLineage) {
        lineageIds.add(edge.target_id);
        includedIds.add(edge.target_id);
        changed = true;
      }
    }
  }

  return {
    nodes: tree.nodes.filter((person) => includedIds.has(person.id)),
    edges: tree.edges.filter(
      (edge) =>
        includedIds.has(edge.source_id) &&
        includedIds.has(edge.target_id) &&
        edge.type !== "lover" &&
        edge.type !== "sibling",
    ),
  };
}

export function adaptTreeToFlow(tree: TreeResponse): TreeGraph {
  return {
    nodes: tree.nodes.map((person) => ({
      id: String(person.id),
      type: "person",
      position: { x: 0, y: 0 },
      data: { person },
    })),
    edges: tree.edges.map((relationship) => ({
      id: `relationship-${relationship.id}`,
      source: String(relationship.source_id),
      target: String(relationship.target_id),
      type: "smoothstep",
      data: { relationship },
    })),
  };
}