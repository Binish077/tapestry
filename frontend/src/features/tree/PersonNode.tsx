import { Handle, Position } from "@xyflow/react";
import type { NodeProps } from "@xyflow/react";

import type { PersonFlowNode } from "../../types/tree";

function formatYears(activeFrom: number | null, activeTo: number | null): string {
  if (activeFrom === null && activeTo === null) return "Dates unknown";
  if (activeFrom === null) return `d. ${activeTo}`;
  if (activeTo === null) return `b. ${activeFrom}`;
  return `${activeFrom}–${activeTo}`;
}

export function PersonNode({ data, selected }: NodeProps<PersonFlowNode>) {
  const { person } = data;
  const initials = person.name
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0])
    .join("");

  return (
    <article className={`person-node${selected ? " is-selected" : ""}`}>
      <Handle
        id="top-target"
        className="person-handle"
        type="target"
        position={Position.Top}
      />
      <Handle
        id="left-target"
        className="person-handle"
        type="target"
        position={Position.Left}
      />
      <Handle
        id="right-target"
        className="person-handle"
        type="target"
        position={Position.Right}
      />
      <div className="portrait-rope" aria-hidden="true">
        <div className="portrait-placeholder">{initials}</div>
      </div>
      <h2 className="person-name">{person.name}</h2>
      <p className="person-years">
        {formatYears(person.active_from, person.active_to)}
      </p>
      <Handle
        id="bottom-source"
        className="person-handle"
        type="source"
        position={Position.Bottom}
      />
      <Handle
        id="left-source"
        className="person-handle"
        type="source"
        position={Position.Left}
      />
      <Handle
        id="right-source"
        className="person-handle"
        type="source"
        position={Position.Right}
      />
    </article>
  );
}