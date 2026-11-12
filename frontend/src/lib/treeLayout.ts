import type { ElkNode } from "elkjs/lib/elk-api";
import type { TreeGraph } from "./treeGraph";

export const PERSON_NODE_WIDTH = 192;
export const PERSON_NODE_HEIGHT = 160;
const LAYER_GAP = 96;
const SIDE_EXIT = 28;
const LINE_SEPARATION = 18;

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

  function sharesBlood(leftId: string, rightId: string): boolean {
    const leftAncestors = ancestorSet(leftId);
    const rightAncestors = ancestorSet(rightId);
    return (
      leftAncestors.has(rightId) ||
      rightAncestors.has(leftId) ||
      [...leftAncestors].some((ancestorId) => rightAncestors.has(ancestorId))
    );
  }

  function propagateDown(): void {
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
  }

  // A shorter recorded lineage, such as Laenor's, would otherwise sit above
  // his spouse. Shift that lineage down when the spouses are not blood kin.
  for (const [leftId, rightId] of marriages) {
    const leftGeneration = bloodGeneration.get(leftId) ?? 0;
    const rightGeneration = bloodGeneration.get(rightId) ?? 0;
    if (leftGeneration === rightGeneration || sharesBlood(leftId, rightId)) continue;

    const shallowId = leftGeneration < rightGeneration ? leftId : rightId;
    const delta = Math.abs(rightGeneration - leftGeneration);
    for (const personId of [shallowId, ...ancestorSet(shallowId)]) {
      const blood = bloodGeneration.get(personId) ?? 0;
      generation.set(personId, Math.max(generation.get(personId) ?? 0, blood + delta));
    }
  }

  propagateDown();

  // Shifting a child can leave one parent a row above the other. A spouse
  // with no recorded parents, such as Corlys, takes their partner's row.
  for (const [leftId, rightId] of marriages) {
    if (sharesBlood(leftId, rightId)) continue;

    const leftParents = parents.get(leftId) ?? [];
    const rightParents = parents.get(rightId) ?? [];
    if (leftParents.length === 0 && rightParents.length === 0) {
      const shared = Math.max(generation.get(leftId) ?? 0, generation.get(rightId) ?? 0);
      generation.set(leftId, shared);
      generation.set(rightId, shared);
      continue;
    }

    if (leftParents.length === 0) {
      generation.set(leftId, generation.get(rightId) ?? 0);
    }
    if (rightParents.length === 0) {
      generation.set(rightId, generation.get(leftId) ?? 0);
    }
  }

  propagateDown();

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

function nodeRect(position: Point): Rectangle {
  return {
    left: position.x,
    right: position.x + PERSON_NODE_WIDTH,
    top: position.y,
    bottom: position.y + PERSON_NODE_HEIGHT,
  };
}

function segmentCrossesBox(start: Point, end: Point, rect: Rectangle): boolean {
  const overlap = rangesOverlap;

  if (Math.abs(start.y - end.y) < 0.5) {
    const throughCard = start.y > rect.top + 1 && start.y < rect.bottom - 1;
    return throughCard && overlap(start.x, end.x, rect.left, rect.right);
  }

  if (Math.abs(start.x - end.x) < 0.5) {
    const throughCard = start.x > rect.left + 1 && start.x < rect.right - 1;
    return throughCard && overlap(start.y, end.y, rect.top, rect.bottom);
  }

  return true;
}

function routeHitsNodes(
  points: Point[],
  obstacles: Array<{ id: string; position: Point }>,
): boolean {
  return obstacles.some(({ position }) => {
    const rect = nodeRect(position);
    return points
      .slice(1)
      .some((point, index) => segmentCrossesBox(points[index], point, rect));
  });
}

interface Segment {
  start: Point;
  end: Point;
}

function segmentLength(segment: Segment): number {
  return Math.hypot(segment.end.x - segment.start.x, segment.end.y - segment.start.y);
}

function rangesOverlap(firstStart: number, firstEnd: number, secondStart: number, secondEnd: number): boolean {
  const start = Math.max(Math.min(firstStart, firstEnd), Math.min(secondStart, secondEnd));
  const end = Math.min(Math.max(firstStart, firstEnd), Math.max(secondStart, secondEnd));
  return end - start > 1;
}

function segmentsOverlap(first: Segment, second: Segment): boolean {
  const firstHorizontal = Math.abs(first.start.y - first.end.y) < 0.5;
  const secondHorizontal = Math.abs(second.start.y - second.end.y) < 0.5;
  const firstVertical = Math.abs(first.start.x - first.end.x) < 0.5;
  const secondVertical = Math.abs(second.start.x - second.end.x) < 0.5;

  if (firstHorizontal && secondHorizontal) {
    return (
      Math.abs(first.start.y - second.start.y) < LINE_SEPARATION &&
      rangesOverlap(first.start.x, first.end.x, second.start.x, second.end.x)
    );
  }

  if (firstVertical && secondVertical) {
    return (
      Math.abs(first.start.x - second.start.x) < LINE_SEPARATION &&
      rangesOverlap(first.start.y, first.end.y, second.start.y, second.end.y)
    );
  }

  return false;
}

function routeOverlaps(
  points: Point[],
  occupied: Segment[],
  ignoredPrefix = 0,
): boolean {
  for (let index = ignoredPrefix; index < points.length - 1; index += 1) {
    const segment = { start: points[index], end: points[index + 1] };
    if (segmentLength(segment) <= SIDE_EXIT + 8) continue;

    if (
      occupied.some(
        (existing) =>
          segmentLength(existing) > SIDE_EXIT + 8 && segmentsOverlap(segment, existing),
      )
    ) {
      return true;
    }
  }

  return false;
}

function rememberRoute(points: Point[], occupied: Segment[]): void {
  for (let index = 0; index < points.length - 1; index += 1) {
    occupied.push({ start: points[index], end: points[index + 1] });
  }
}

function interiorCrossing(first: Segment, second: Segment): Point | undefined {
  const firstHorizontal = Math.abs(first.start.y - first.end.y) < 0.5;
  const firstVertical = Math.abs(first.start.x - first.end.x) < 0.5;
  const secondHorizontal = Math.abs(second.start.y - second.end.y) < 0.5;
  const secondVertical = Math.abs(second.start.x - second.end.x) < 0.5;
  if (!(firstHorizontal && secondVertical) && !(firstVertical && secondHorizontal)) {
    return undefined;
  }

  const horizontal = firstHorizontal ? first : second;
  const vertical = firstVertical ? first : second;
  const x = vertical.start.x;
  const y = horizontal.start.y;
  const inside = (value: number, start: number, end: number) =>
    value > Math.min(start, end) + 1 && value < Math.max(start, end) - 1;

  if (!inside(x, horizontal.start.x, horizontal.end.x)) return undefined;
  if (!inside(y, vertical.start.y, vertical.end.y)) return undefined;
  return { x, y };
}

function sideExitDistance(span: number): number {
  const room = Math.max(0, Math.abs(span) / 2 - 8);
  return Math.min(SIDE_EXIT, room);
}

function steppedMarriageRoute(
  start: Point,
  end: Point,
  laneY: number,
  sourceIsLeft: boolean,
): Point[] {
  const direction = sourceIsLeft ? 1 : -1;
  const exit = sideExitDistance(end.x - start.x);
  const startOut = { x: start.x + direction * exit, y: start.y };
  const endOut = { x: end.x - direction * exit, y: end.y };
  const points = [start];

  if (exit > 0) points.push(startOut);
  points.push({ x: startOut.x, y: laneY }, { x: endOut.x, y: laneY });
  if (exit > 0) points.push(endOut);
  points.push(end);
  return points;
}

function marriageJunction(points: Point[]): Point {
  let junction = {
    x: (points[0].x + points[points.length - 1].x) / 2,
    y: points[0].y,
  };
  let longest = -1;

  for (let index = 0; index < points.length - 1; index += 1) {
    const current = points[index];
    const next = points[index + 1];
    if (current.y !== next.y) continue;

    const length = Math.abs(next.x - current.x);
    if (length <= longest) continue;
    longest = length;
    junction = { x: (current.x + next.x) / 2, y: current.y };
  }

  return junction;
}

function getMarriageRoute(
  edge: TreeGraph["edges"][number],
  positions: Map<string, Point>,
  nodes: TreeGraph["nodes"],
  occupied: Segment[],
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
  const obstacles = nodes.map((node) => ({
    id: node.id,
    position: positions.get(node.id) ?? node.position,
  }));
  const directRoute = [start, end];
  const missesPeople = (points: Point[]) => !routeHitsNodes(points, obstacles);
  const missesLines = (points: Point[]) => !routeOverlaps(points, occupied);

  if (start.y === end.y && missesPeople(directRoute) && missesLines(directRoute)) {
    return directRoute;
  }

  const lowerLane = Math.max(start.y, end.y) + PERSON_NODE_HEIGHT / 2 + 28;
  const upperLane = Math.min(start.y, end.y) - PERSON_NODE_HEIGHT / 2 - 28;
  let clearOfPeople: Point[] | undefined;
  for (let offset = 0; offset < 720; offset += LINE_SEPARATION) {
    for (const laneY of [lowerLane + offset, upperLane - offset]) {
      const candidate = steppedMarriageRoute(start, end, laneY, sourceIsLeft);
      if (!missesPeople(candidate)) continue;
      if (!clearOfPeople) clearOfPeople = candidate;
      if (missesLines(candidate)) return candidate;
    }
  }

  if (clearOfPeople) return clearOfPeople;

  let laneY = Math.max(start.y, end.y);
  const spanLeft = Math.min(start.x, end.x);
  const spanRight = Math.max(start.x, end.x);
  for (const obstacle of obstacles) {
    const rect = nodeRect(obstacle.position);
    if (rangesOverlap(spanLeft, spanRight, rect.left, rect.right)) {
      laneY = Math.max(laneY, rect.bottom + SIDE_EXIT);
    }
  }
  return steppedMarriageRoute(start, end, laneY, sourceIsLeft);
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
  const obstacles = laidOutNodes.map((node) => ({
    id: node.id,
    position: node.position,
  }));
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
  const occupied: Segment[] = [];
  for (const marriage of routedEdges) {
    if (marriage.data?.relationship.type !== "marriage") continue;

    const source = laidOutPositions.get(marriage.source);
    const target = laidOutPositions.get(marriage.target);
    if (!source || !target) continue;
    const points = getMarriageRoute(marriage, laidOutPositions, laidOutNodes, occupied);
    if (!points) continue;

    rememberRoute(points, occupied);
    const junction = marriageJunction(points);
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
    ].sort((left, right) => left.localeCompare(right));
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

  for (const edge of renderedEdges) {
    if (edge.data?.relationship.type !== "parent_child" || !edge.data) continue;

    const parent = laidOutPositions.get(edge.source);
    const child = laidOutPositions.get(edge.target);
    if (!parent || !child) continue;

    const start = edge.data.junction ?? {
      x: parent.x + PERSON_NODE_WIDTH / 2,
      y: parent.y + PERSON_NODE_HEIGHT,
    };
    const end = {
      x: child.x + PERSON_NODE_WIDTH / 2,
      y: child.y,
    };
    const points = parentChildRoute(start, end, occupied, obstacles);
    edge.data.routePoints = points;
    rememberRoute(points, occupied);
  }

  assignCrossingGaps(renderedEdges);

  return {
    ...graph,
    nodes: laidOutNodes,
    edges: renderedEdges,
  };
}

function parentChildRoute(
  start: Point,
  end: Point,
  occupied: Segment[],
  obstacles: Array<{ id: string; position: Point }>,
): Point[] {
  const buses: number[] = [];
  for (let busY = start.y + SIDE_EXIT; busY < end.y - 8; busY += LINE_SEPARATION) {
    buses.push(busY);
  }

  const attempts: Array<{ points: Point[]; sharedStem: boolean }> = [];
  if (Math.abs(start.x - end.x) < 1) {
    attempts.push({ points: [start, end], sharedStem: false });
  }
  for (const busY of buses) {
    attempts.push({
      points: [start, { x: start.x, y: busY }, { x: end.x, y: busY }, end],
      sharedStem: true,
    });
  }
  for (const direction of [1, -1]) {
    for (let step = 1; step <= 4; step += 1) {
      const x = start.x + direction * step * LINE_SEPARATION;
      for (const busY of buses) {
        attempts.push({
          points: [
            start,
            { x, y: start.y },
            { x, y: busY },
            { x: end.x, y: busY },
            end,
          ],
          sharedStem: false,
        });
      }
    }
  }

  const clearOfBoxes = attempts.filter((attempt) => !routeHitsNodes(attempt.points, obstacles));
  const separated = clearOfBoxes.find(
    (attempt) => !routeOverlaps(attempt.points, occupied, attempt.sharedStem ? 1 : 0),
  );
  if (separated) return separated.points;
  if (clearOfBoxes.length > 0) return clearOfBoxes[0].points;

  const direct = [start, end];
  return direct;
}

function assignCrossingGaps(edges: TreeGraph["edges"]): void {
  const routed = edges.filter((edge) => (edge.data?.routePoints?.length ?? 0) > 1);

  for (let leftIndex = 0; leftIndex < routed.length; leftIndex += 1) {
    for (let rightIndex = leftIndex + 1; rightIndex < routed.length; rightIndex += 1) {
      const left = routed[leftIndex];
      const right = routed[rightIndex];
      const leftPoints = left.data?.routePoints ?? [];
      const rightPoints = right.data?.routePoints ?? [];

      for (let leftPoint = 0; leftPoint < leftPoints.length - 1; leftPoint += 1) {
        const leftSegment = { start: leftPoints[leftPoint], end: leftPoints[leftPoint + 1] };
        const leftVertical = Math.abs(leftSegment.start.x - leftSegment.end.x) < 0.5;

        for (let rightPoint = 0; rightPoint < rightPoints.length - 1; rightPoint += 1) {
          const rightSegment = {
            start: rightPoints[rightPoint],
            end: rightPoints[rightPoint + 1],
          };
          const crossing = interiorCrossing(leftSegment, rightSegment);
          if (!crossing) continue;

          const rightVertical = Math.abs(rightSegment.start.x - rightSegment.end.x) < 0.5;
          const broken = leftVertical && !rightVertical ? left : right;
          if (!broken.data) continue;

          const gaps = broken.data.gaps ?? [];
          if (gaps.some((gap) => Math.hypot(gap.x - crossing.x, gap.y - crossing.y) < 1)) {
            continue;
          }
          broken.data.gaps = [...gaps, crossing];
        }
      }
    }
  }
}