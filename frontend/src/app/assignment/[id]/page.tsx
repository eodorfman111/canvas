"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { api, type Assignment } from "@/lib/api";
import { formatDateTime, formatRelative } from "@/lib/dates";
import { sanitizeHtml } from "@/lib/sanitize";

export default function AssignmentPage() {
  const params = useParams<{ id: string }>();
  const [assignment, setAssignment] = useState<Assignment | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .assignment(Number(params.id))
      .then(setAssignment)
      .catch((err: unknown) =>
        setError(err instanceof Error ? err.message : "Failed to load assignment"),
      );
  }, [params.id]);

  if (error) return <p className="text-sm text-red-300">{error}</p>;
  if (!assignment) return <p className="text-slate-400">Loading…</p>;

  return (
    <div className="space-y-5">
      <Link href="/" className="text-sm text-sky-400">
        ‹ Back
      </Link>

      <header>
        <p className="text-xs uppercase tracking-wide text-slate-400">{assignment.course_name}</p>
        <h1 className="mt-1 text-2xl font-bold leading-tight">{assignment.name}</h1>
      </header>

      <dl className="grid grid-cols-2 gap-3 text-sm">
        <div className="rounded-xl bg-slate-900 p-3">
          <dt className="text-xs text-slate-500">Due</dt>
          <dd>{formatDateTime(assignment.due_at)}</dd>
          <dd className="text-xs text-slate-400">{formatRelative(assignment.due_at)}</dd>
        </div>
        <div className="rounded-xl bg-slate-900 p-3">
          <dt className="text-xs text-slate-500">Start by ({assignment.buffer_days}d buffer)</dt>
          <dd>{formatDateTime(assignment.buffered_due_at)}</dd>
        </div>
        <div className="rounded-xl bg-slate-900 p-3">
          <dt className="text-xs text-slate-500">Points</dt>
          <dd>{assignment.points_possible ?? "—"}</dd>
        </div>
        <div className="rounded-xl bg-slate-900 p-3">
          <dt className="text-xs text-slate-500">Status</dt>
          <dd className="capitalize">
            {assignment.manually_completed ? "done" : assignment.submission_status}
          </dd>
        </div>
      </dl>

      <button
        onClick={() =>
          api
            .setCompletion(assignment.id, !assignment.manually_completed)
            .then(setAssignment)
            .catch((err: unknown) =>
              setError(err instanceof Error ? err.message : "Failed to update"),
            )
        }
        className="w-full rounded-lg border border-slate-700 py-2 text-sm"
      >
        {assignment.manually_completed ? "Mark not done" : "Mark done"}
      </button>

      {assignment.html_url && (
        <a
          href={assignment.html_url}
          target="_blank"
          rel="noreferrer"
          className="block rounded-lg bg-sky-600 py-3 text-center font-medium"
        >
          Open in Canvas
        </a>
      )}

      {assignment.description && (
        <div
          className="prose prose-invert max-w-none text-sm text-slate-300"
          dangerouslySetInnerHTML={{ __html: sanitizeHtml(assignment.description) }}
        />
      )}
    </div>
  );
}
