import Link from "next/link";

import type { Assignment } from "@/lib/api";
import { formatDateTime, formatRelative, urgencyClass } from "@/lib/dates";

export default function AssignmentCard({ assignment }: { assignment: Assignment }) {
  return (
    <Link
      href={`/assignment/${assignment.id}`}
      className={`block rounded-xl border-l-4 bg-slate-900 p-4 shadow ${urgencyClass(
        assignment.due_at,
      )}`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="truncate text-xs uppercase tracking-wide text-slate-400">
            {assignment.course_name}
          </p>
          <h3 className="mt-1 font-semibold leading-snug">{assignment.name}</h3>
        </div>
        {assignment.points_possible !== null && (
          <span className="shrink-0 rounded-full bg-slate-800 px-2 py-1 text-xs text-slate-300">
            {assignment.points_possible} pts
          </span>
        )}
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
        <span className="font-medium text-slate-200">{formatRelative(assignment.due_at)}</span>
        <span className="text-slate-500">{formatDateTime(assignment.due_at)}</span>
      </div>
      <p className="mt-1 text-xs text-slate-500">
        Buffer {assignment.buffer_days}d &middot; start by {formatDateTime(assignment.buffered_due_at)}
      </p>
    </Link>
  );
}
