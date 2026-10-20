import type { ElkNode } from "elkjs/lib/elk-api";
import type { TreeGraph } from "./treeGraph";

export const PERSON_NODE_WIDTH = 192;
export const PERSON_NODE_HEIGHT = 160;
const LAYER_GAP = 96;
const MARRIAGE_ROUTE_CLEARANCE = 12;

function assignGenerations(graph: TreeGraph): Map<string, number> {
  const parents = new Map<string, string[]>();
  const children = new Map<string, string[]>();
  const marriages: Array<[string, string]> = [];

  for (const node of graph.nodes) {
    parents.set(node.id, []);
    children.set(node.id, []);
  }

  for (const edge of graph.edges) {
    const relationshipType = edge.data?.relationship.type;
    if (relationshipType === "parent_child") {
      parents.get(edge.target)?.push(edge.source);
      children.get(edge.source)?.push(edge.target);
    } else if (relationshipType === "marriage") {
      marriages.push([edge.source, edge.target]);
    }
  }

  const bloodGeneration = new Map<string, number>();
  const visiting = new Set<string>();

  function depth(id: string): number {
    const cached = bloodGeneration.get(id);
    if (cached !== undefined) return cached;
    if (visiting.has(id)) return 0;

    visiting.add(id);
    const parentIds = parents.get(id) ?? [];
    const generation =
      parentIds.length === 0 ? 0 : 1 + Math.max(...parentIds.map(depth));
    visiting.delete(id);
    bloodGeneration.set(id, generation);
    return generation;
  }

  for (const node of graph.nodes) depth(node.id);

  const ancestors = new Map<string, Set<string>>();

  function ancestorSet(id: string): Set<string> {
    const cached = ancestors.get(id);
    if (cached) return cached;

    const set = new Set<string>();
    ancestors.set(id, set);
    for (const parentId of parents.get(id) ?? []) {
      set.add(parentId);
      for (const ancestorId of ancestorSet(parentId)) set.add(ancestorId);
    }
    return set;
  }

  const generation = new Map(bloodGeneration);

  // A shorter recorded lineage, such as Laenor's, would otherwise sit above
  // his spouse. Shift that lineage down when the spouses are not blood kin.
  for (const [leftId, rightId] of marriages) {
    const leftGeneration = bloodGeneration.get(leftId) ?? 0;
    const rightGeneration = bloodGeneration.get(rightId) ?? 0;
    if (leftGeneration === rightGeneration) continue;

    const leftAncestors = ancestorSet(leftId);
    const rightAncestors = ancestorSet(rightId);
    const sharesBlood =
      leftAncestors.has(rightId) ||
      rightAncestors.has(leftId) ||
      [...leftAncestors].some((ancestorId) => rightAncestors.has(ancestorId));
    if (sharesBlood) continue;

    const shallowId = leftGeneration < rightGeneration ? leftId : rightId;
    const delta = Math.abs(rightGeneration - leftGeneration);
    for (const personId of [shallowId, ...ancestorSet(shallowId)]) {
      const blood = bloodGeneration.get(personId) ?? 0;
      generation.set(personId, Math.max(generation.get(personId) ?? 0, blood + delta));
    }
  }

  const remainingParents = new Map(
    [...parents].map(([id, parentIds]) => [id, parentIds.length]),
  );
  const queue = [...remainingParents]
    .filter(([, count]) => count === 0)
    .map(([id]) => id);

  while (queue.length > 0) {
    const id = queue.shift();
    if (id === undefined) break;

    for (const childId of children.get(id) ?? []) {
      const parentGeneration = generation.get(id) ?? 0;
      generation.set(
        childId,
        Math.max(generation.get(childId) ?? 0, parentGeneration + 1),
      );
      const remaining = (remainingParents.get(childId) ?? 1) - 1;
      remainingParents.set(childId, remaining);
      if (remaining === 0) queue.push(childId);
    }
  }

  return generation;
}

interface Point {
  x: number;
  y: number;
}

interface Rectangle {
  left: number;
  right: number;
  top: number;
  bottom: number;
}

function segmentHitsRectangle(start: Point, end: Point, rect: Rectangle): boolean {
  if (start.y === end.y) {
    return (
      start.y >= rect.top &&
      start.y <= rect.bottom &&
      Math.max(Math.min(start.x, end.x), rect.left) <
        Math.min(Math.max(start.x, end.x), rect.right)
    );
  }

  if (start.x === end.x) {
    return (
      start.x >= rect.left &&
      start.x <= rect.right &&
      Math.max(Math.min(start.y, end.y), rect.top) <
        Math.min(Math.max(start.y, end.y), rect.bottom)
    );
  }

  return true;
}

function routeHitsNodes(
  points: Point[],
  obstacles: Array<{ id: string; position: Point }>,
  endpoints: Set<string>,
): boolean {
  return obstacles.some(({ id, position }) => {
    if (endpoints.has(id)) return false;

    const rect = {
      left: position.x - MARRIAGE_ROUTE_CLEARANCE,
      right: position.x + PERSON_NODE_WIDTH + MARRIAGE_ROUTE_CLEARANCE,
      top: position.y - MARRIAGE_ROUTE_CLEARANCE,
      bottom: position.y + PERSON_NODE_HEIGHT + MARRIAGE_ROUTE_CLEARANCE,
    };

    return points
      .slice(1)
      .some((point, index) => segmentHitsRectangle(points[index], point, rect));
  });
}

function getMarriageRoute(
  edge: TreeGraph["edges"][number],
  positions: Map<string, Point>,
  nodes: TreeGraph["nodes"],
): Point[] | undefined {
  const source = positions.get(edge.source);
  const target = positions.get(edge.target);
  if (!source || !target) return undefined;

  const sourceIsLeft = source.x <= target.x;
  const start = {
    x: source.x + (sourceIsLeft ? PERSON_NODE_WIDTH : 0),
    y: source.y + PERSON_NODE_HEIGHT / 2,
  };
  const end = {
    x: target.x + (sourceIsLeft ? 0 : PERSON_NODE_WIDTH),
    y: target.y + PERSON_NODE_HEIGHT / 2,
  };
  const endpoints = new Set([edge.source, edge.target]);
  const obstacles = nodes.map((node) => ({
    id: node.id,
    position: positions.get(node.id) ?? node.position,
  }));
  const directRoute = [start, end];

  if (
    start.y === end.y &&
    !routeHitsNodes(directRoute, obstacles, endpoints)
  ) {
    return directRoute;
  }

  const lowerLane = Math.max(start.y, end.y) + PERSON_NODE_HEIGHT / 2 + 28;
  const upperLane = Math.min(start.y, end.y) - PERSON_NODE_HEIGHT / 2 - 28;
  for (let offset = 0; offset < PERSON_NODE_HEIGHT * 8; offset += 24) {
    for (const laneY of [lowerLane + offset, upperLane - offset]) {
      const candidate = [
        start,
        { x: start.x, y: laneY },
        { x: end.x, y: laneY },
        end,
      ];
      if (!routeHitsNodes(candidate, obstacles, endpoints)) return candidate;
    }
  }

  return directRoute;
}

export async function layoutTreeGraph(graph: TreeGraph): Promise<TreeGraph> {
  const { default: ELK } = await import("elkjs/lib/elk.bundled.js");
  const elk = new ELK();
  const generations = assignGenerations(graph);
  const layoutInput: ElkNode = {
    id: "targaryen-family-tree",
    layoutOptions: {
      "elk.algorithm": "layered",
      "elk.direction": "DOWN",
      "elk.layered.layering.strategy": "INTERACTIVE",
      "elk.spacing.nodeNode": "40",
      "elk.layered.spacing.nodeNodeBetweenLayers": String(LAYER_GAP),
    },
    children: graph.nodes.map((node, index) => ({
      id: node.id,
      width: PERSON_NODE_WIDTH,
      height: PERSON_NODE_HEIGHT,
      x: index * (PERSON_NODE_WIDTH + 40),
      y: (generations.get(node.id) ?? 0) * (PERSON_NODE_HEIGHT + LAYER_GAP),
    })),
    edges: graph.edges
      .filter((edge) => edge.data?.relationship.type === "parent_child")
      .map((edge) => ({
        id: edge.id,
        sources: [edge.source],
        targets: [edge.target],
      })),
  };

  const layout = await elk.layout(layoutInput);
  const positions = new Map(
    (layout.children ?? []).map((node) => [
      node.id,
      { x: node.x ?? 0, y: node.y ?? 0 },
    ]),
  );
  const laidOutNodes = graph.nodes.map((node) => ({
    ...node,
    width: PERSON_NODE_WIDTH,
    height: PERSON_NODE_HEIGHT,
    position: positions.get(node.id) ?? node.position,
  }));
  const laidOutPositions = new Map(
    laidOutNodes.map((node) => [node.id, node.position]),
  );
  const routedEdges = graph.edges.map((edge) => {
    const relationshipType = edge.data?.relationship.type;

    if (relationshipType === "marriage") {
      const sourcePosition = laidOutPositions.get(edge.source);
      const targetPosition = laidOutPositions.get(edge.target);
      const sourceIsLeft =
        sourcePosition && targetPosition
          ? sourcePosition.x <= targetPosition.x
          : true;

      return {
        ...edge,
        sourceHandle: sourceIsLeft ? "right-source" : "left-source",
        targetHandle: sourceIsLeft ? "left-target" : "right-target",
      };
    }

    if (relationshipType === "parent_child") {
      return {
        ...edge,
        sourceHandle: "bottom-source",
        targetHandle: "top-target",
      };
    }

    return edge;
  });

  const marriageRoutes = new Map<
    string,
    { points: Point[]; junction: Point }
  >();
  for (const marriage of routedEdges) {
    if (marriage.data?.relationship.type !== "marriage") continue;

    const source = laidOutPositions.get(marriage.source);
    const target = laidOutPositions.get(marriage.target);
    if (!source || !target) continue;
    const points = getMarriageRoute(marriage, laidOutPositions, laidOutNodes);
    if (!points) continue;

    const junction =
      points.length === 4
        ? { x: (points[1].x + points[2].x) / 2, y: points[1].y }
        : { x: (points[0].x + points[1].x) / 2, y: points[0].y };
    marriageRoutes.set(marriage.id, { points, junction });
  }

  const parentChildEdges = routedEdges.filter(
    (edge) => edge.data?.relationship.type === "parent_child",
  );
  const consumedParentEdges = new Set<string>();
  const renderedEdges = routedEdges
    .filter((edge) => edge.data?.relationship.type !== "parent_child")
    .map((edge) => {
      const route = marriageRoutes.get(edge.id);
      return route && edge.data
        ? {
            ...edge,
            data: { ...edge.data, routePoints: route.points },
          }
        : edge;
    });

  for (const parentEdge of parentChildEdges) {
    if (consumedParentEdges.has(parentEdge.id)) continue;

    const spousePair = routedEdges.find((edge) => {
      if (edge.data?.relationship.type !== "marriage") return false;
      const otherParent =
        edge.source === parentEdge.source
          ? edge.target
          : edge.target === parentEdge.source
            ? edge.source
            : undefined;
      return (
        otherParent !== undefined &&
        parentChildEdges.some(
          (candidate) =>
            candidate.target === parentEdge.target &&
            candidate.source === otherParent &&
            !consumedParentEdges.has(candidate.id),
        )
      );
    });

    if (!spousePair) {
      renderedEdges.push(parentEdge);
      consumedParentEdges.add(parentEdge.id);
      continue;
    }

    const otherParent =
      spousePair.source === parentEdge.source
        ? spousePair.target
        : spousePair.source;
    const otherParentEdge = parentChildEdges.find(
      (candidate) =>
        candidate.target === parentEdge.target &&
        candidate.source === otherParent &&
        !consumedParentEdges.has(candidate.id),
    );
    if (!otherParentEdge) {
      renderedEdges.push(parentEdge);
      consumedParentEdges.add(parentEdge.id);
      continue;
    }

    const parentRelationship = parentEdge.data?.relationship;
    const otherParentRelationship = otherParentEdge.data?.relationship;
    if (!parentRelationship || !otherParentRelationship) {
      renderedEdges.push(parentEdge, otherParentEdge);
      consumedParentEdges.add(parentEdge.id);
      consumedParentEdges.add(otherParentEdge.id);
      continue;
    }

    consumedParentEdges.add(parentEdge.id);
    consumedParentEdges.add(otherParentEdge.id);
    const relationshipIds = [
      ...parentRelationship.relationship_ids,
      ...otherParentRelationship.relationship_ids,
    ].sort((left, right) => left - right);
    const relationshipTypes = Array.from(
      new Set([
        ...parentRelationship.relationship_types,
        ...otherParentRelationship.relationship_types,
      ]),
    );

    renderedEdges.push({
      ...parentEdge,
      id: `relationship-${relationshipIds[0]}`,
      data: {
        ...parentEdge.data,
        relationship: {
          ...parentRelationship,
          id: relationshipIds[0],
          relationship_ids: relationshipIds,
          relationship_types: relationshipTypes,
        },
        junction: marriageRoutes.get(spousePair.id)?.junction,
      },
    });
  }

  return {
    ...graph,
    nodes: laidOutNodes,
    edges: renderedEdges,
  };
}