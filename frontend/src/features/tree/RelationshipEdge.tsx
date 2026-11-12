import { BaseEdge, getSmoothStepPath, Position } from "@xyflow/react";
import type { EdgeProps } from "@xyflow/react";

import type { RelationshipFlowEdge } from "../../types/tree";

interface Point {
  x: number;
  y: number;
}

function roundedOrthogonalPath(points: Point[], radius: number): string {
  if (points.length < 2) return "";

  const commands = [`M ${points[0].x} ${points[0].y}`];
  for (let index = 1; index < points.length - 1; index += 1) {
    const previous = points[index - 1];
    const current = points[index];
    const next = points[index + 1];
    const incomingLength = Math.hypot(current.x - previous.x, current.y - previous.y);
    const outgoingLength = Math.hypot(next.x - current.x, next.y - current.y);
    const cornerRadius = Math.min(radius, incomingLength / 2, outgoingLength / 2);

    if (cornerRadius === 0) {
      commands.push(`L ${current.x} ${current.y}`);
      continue;
    }

    const before = {
      x: current.x - ((current.x - previous.x) / incomingLength) * cornerRadius,
      y: current.y - ((current.y - previous.y) / incomingLength) * cornerRadius,
    };
    const after = {
      x: current.x + ((next.x - current.x) / outgoingLength) * cornerRadius,
      y: current.y + ((next.y - current.y) / outgoingLength) * cornerRadius,
    };

    commands.push(`L ${before.x} ${before.y}`);
    commands.push(`Q ${current.x} ${current.y} ${after.x} ${after.y}`);
  }

  const last = points[points.length - 1];
  commands.push(`L ${last.x} ${last.y}`);
  return commands.join(" ");
}

function splitAtGaps(points: Point[], gaps: Point[]): Point[][] {
  const subpaths: Point[][] = [[points[0]]];

  for (let index = 0; index < points.length - 1; index += 1) {
    const start = points[index];
    const end = points[index + 1];
    const cuts = gaps
      .filter((gap) => pointOnOpenSegment(gap, start, end))
      .sort(
        (left, right) =>
          Math.hypot(left.x - start.x, left.y - start.y) -
          Math.hypot(right.x - start.x, right.y - start.y),
      );

    for (const cut of cuts) {
      subpaths[subpaths.length - 1].push(moveToward(cut, start, CROSSING_GAP));
      subpaths.push([moveToward(cut, end, CROSSING_GAP)]);
    }

    subpaths[subpaths.length - 1].push(end);
  }

  return subpaths.filter((subpath) => subpath.length >= 2);
}

function pointOnOpenSegment(point: Point, start: Point, end: Point): boolean {
  if (Math.abs(start.y - end.y) < 0.5 && Math.abs(point.y - start.y) < 0.5) {
    return (
      point.x > Math.min(start.x, end.x) + CROSSING_GAP &&
      point.x < Math.max(start.x, end.x) - CROSSING_GAP
    );
  }

  if (Math.abs(start.x - end.x) < 0.5 && Math.abs(point.x - start.x) < 0.5) {
    return (
      point.y > Math.min(start.y, end.y) + CROSSING_GAP &&
      point.y < Math.max(start.y, end.y) - CROSSING_GAP
    );
  }

  return false;
}

function moveToward(point: Point, target: Point, distance: number): Point {
  const length = Math.hypot(target.x - point.x, target.y - point.y);
  if (length === 0) return point;

  return {
    x: point.x + ((target.x - point.x) / length) * distance,
    y: point.y + ((target.y - point.y) / length) * distance,
  };
}

const CROSSING_GAP = 10;

const THREAD_COLORS = {
  parent_child: "#8b3038",
  marriage: "#426d9a",
  lover: "#4b7657",
  sibling: "#a47b2b",
} as const;

export function RelationshipEdge(props: EdgeProps<RelationshipFlowEdge>) {
  const junction = props.data?.junction;
  const [flowPath] = getSmoothStepPath({
    sourceX: junction?.x ?? props.sourceX,
    sourceY: junction?.y ?? props.sourceY,
    sourcePosition: junction ? Position.Bottom : props.sourcePosition,
    targetX: props.targetX,
    targetY: props.targetY,
    targetPosition: props.targetPosition,
    borderRadius: 12,
  });
  const routePoints = props.data?.routePoints;
  const path = routePoints
    ? splitAtGaps(routePoints, props.data?.gaps ?? [])
        .map((subpath) => roundedOrthogonalPath(subpath, 12))
        .join(" ")
    : flowPath;
  const relationshipType = props.data?.relationship.type ?? "parent_child";
  const color = THREAD_COLORS[relationshipType];

  return (
    <g className={`relationship-thread thread-${relationshipType}`}>
      <BaseEdge path={path} style={{ stroke: "#261d19", strokeWidth: 8, opacity: 0.16 }} />
      <BaseEdge path={path} style={{ stroke: color, strokeWidth: 5 }} />
      <BaseEdge path={path} style={{ stroke: "#fff8e9", strokeWidth: 1.25, opacity: 0.8 }} />
    </g>
  );
}