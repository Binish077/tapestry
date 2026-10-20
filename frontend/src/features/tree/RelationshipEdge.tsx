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
  const path = props.data?.routePoints
    ? roundedOrthogonalPath(props.data.routePoints, 12)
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