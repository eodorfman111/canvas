"use client";

import Link from "next/link";
import { useState } from "react";

import { api, type Assignment } from "@/lib/api";
import { formatDateTime, formatRelative, urgencyClass } from "@/lib/dates";

type Props = {
  assignment: Assignment;
  onCompletionChange?: (assignment: Assignment) => void;
};

export default function AssignmentCard({ assignment, onCompletionChange }: Props) {
  const [busy, setBusy] = useState(false);

  async function toggleDone() {
    setBusy(true);
    try {
      onCompletionChange?.(await api.setCompletion(assignment.id, !assignment.manually_completed));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      className={`flex items-start gap-3 rounded-xl border-l-4 bg-slate-900 p-4 shadow ${urgencyClass(
        assignment.due_at,
      )}`}
    >
      {assignment.kind === "event" ? (
        <span className="mt-1 shrink-0 rounded bg-slate-800 px-1.5 py-0.5 text-[10px] uppercase tracking-wide text-slate-400">
          class
        </span>
      ) : (
        <button
          type="button"
          onClick={toggleDone}
          disabled={busy}
          aria-label={assignment.manually_completed ? "Mark not done" : "Mark done"}
          className={`mt-1 h-5 w-5 shrink-0 rounded border ${
            assignment.manually_completed
              ? "border-emerald-500 bg-emerald-500 text-slate-950"
              : "border-slate-600"
          } text-xs leading-none disabled:opacity-50`}
        >
          {assignment.manually_completed ? "✓" : ""}
        </button>
      )}
      <Link href={`/assignment/${assignment.id}`} className="min-w-0 flex-1">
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
          Buffer {assignment.buffer_days}d &middot; start by{" "}
          {formatDateTime(assignment.buffered_due_at)}
          {assignment.source !== "canvas_api" && (
            <> &middot; {assignment.source === "ics" ? "calendar feed" : "imported"}</>
          )}
        </p>
      </Link>
    </div>
  );
}
