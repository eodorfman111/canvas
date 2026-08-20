"use client";

import { useCallback, useEffect, useState } from "react";

import AssignmentCard from "@/components/AssignmentCard";
import { api, type Assignment, type Brief } from "@/lib/api";

export default function TodayPage() {
  const [brief, setBrief] = useState<Brief | null>(null);
  const [soon, setSoon] = useState<Assignment[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [syncing, setSyncing] = useState(false);

  const load = useCallback(async () => {
    try {
      const [today, upcoming] = await Promise.all([api.today(), api.upcoming(7)]);
      setBrief(today);
      setSoon(upcoming);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load brief");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleSync() {
    setSyncing(true);
    try {
      await api.sync();
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sync failed");
    } finally {
      setSyncing(false);
    }
  }

  return (
    <div className="space-y-6">
      <header className="flex items-end justify-between">
        <div>
          <h1 className="text-2xl font-bold">Today</h1>
          <p className="text-sm text-slate-400">
            {new Date().toLocaleDateString(undefined, {
              weekday: "long",
              month: "long",
              day: "numeric",
            })}
          </p>
        </div>
        <button
          onClick={handleSync}
          disabled={syncing}
          className="rounded-lg bg-sky-600 px-3 py-2 text-sm font-medium disabled:opacity-50"
        >
          {syncing ? "Syncing…" : "Sync"}
        </button>
      </header>

      {error && (
        <p className="rounded-lg border border-red-800 bg-red-950 p-3 text-sm text-red-200">
          {error}
        </p>
      )}

      <section className="space-y-3">
        {brief && brief.items.length === 0 && (
          <p className="rounded-xl border border-slate-800 bg-slate-900 p-6 text-center text-slate-400">
            Nothing inside your {brief.buffer_days}-day buffer. Enjoy the breathing room.
          </p>
        )}
        {brief?.items.map((assignment) => (
          <AssignmentCard key={assignment.id} assignment={assignment} onCompletionChange={load} />
        ))}
      </section>

      {soon.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-400">
            Coming up this week
          </h2>
          {soon.map((assignment) => (
            <AssignmentCard key={assignment.id} assignment={assignment} onCompletionChange={load} />
          ))}
        </section>
      )}
    </div>
  );
}
