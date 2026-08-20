"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { api, type Assignment } from "@/lib/api";
import { formatDateTime, monthGrid, parseUtc, toIsoDate, urgencyClass } from "@/lib/dates";

const WEEKDAYS = ["S", "M", "T", "W", "T", "F", "S"];

export default function CalendarPage() {
  const [anchor, setAnchor] = useState(() => new Date());
  const [items, setItems] = useState<Assignment[]>([]);
  const [selected, setSelected] = useState<string>(() => toIsoDate(new Date()));
  const [error, setError] = useState<string | null>(null);

  const days = useMemo(() => monthGrid(anchor), [anchor]);

  useEffect(() => {
    const start = toIsoDate(days[0]);
    const end = toIsoDate(days[days.length - 1]);
    api
      .calendar(start, end)
      .then(setItems)
      .catch((err: unknown) =>
        setError(err instanceof Error ? err.message : "Failed to load calendar"),
      );
  }, [days]);

  const byDay = useMemo(() => {
    const map = new Map<string, Assignment[]>();
    for (const item of items) {
      const date = parseUtc(item.buffered_due_at);
      if (!date) continue;
      const key = toIsoDate(date);
      map.set(key, [...(map.get(key) ?? []), item]);
    }
    return map;
  }, [items]);

  const selectedItems = byDay.get(selected) ?? [];

  function shiftMonth(delta: number) {
    setAnchor(new Date(anchor.getFullYear(), anchor.getMonth() + delta, 1));
  }

  return (
    <div className="space-y-5">
      <header className="flex items-center justify-between">
        <button onClick={() => shiftMonth(-1)} className="rounded-lg bg-slate-800 px-3 py-2 text-sm">
          ‹
        </button>
        <h1 className="text-lg font-bold">
          {anchor.toLocaleDateString(undefined, { month: "long", year: "numeric" })}
        </h1>
        <button onClick={() => shiftMonth(1)} className="rounded-lg bg-slate-800 px-3 py-2 text-sm">
          ›
        </button>
      </header>

      <p className="text-center text-xs text-slate-500">Dates show buffered start dates</p>

      {error && <p className="text-sm text-red-300">{error}</p>}

      <div className="grid grid-cols-7 gap-1 text-center text-xs text-slate-500">
        {WEEKDAYS.map((day, index) => (
          <span key={`${day}-${index}`}>{day}</span>
        ))}
      </div>
      <div className="grid grid-cols-7 gap-1">
        {days.map((day) => {
          const key = toIsoDate(day);
          const count = byDay.get(key)?.length ?? 0;
          const inMonth = day.getMonth() === anchor.getMonth();
          const isToday = key === toIsoDate(new Date());
          return (
            <button
              key={key}
              onClick={() => setSelected(key)}
              className={`aspect-square rounded-lg border text-sm ${
                selected === key ? "border-sky-500 bg-slate-800" : "border-slate-800 bg-slate-900"
              } ${inMonth ? "text-slate-100" : "text-slate-600"}`}
            >
              <span className={isToday ? "font-bold text-sky-400" : ""}>{day.getDate()}</span>
              {count > 0 && (
                <span className="mx-auto mt-1 block h-1.5 w-1.5 rounded-full bg-sky-400" />
              )}
            </button>
          );
        })}
      </div>

      <section className="space-y-3">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-400">
          {new Date(`${selected}T12:00:00`).toLocaleDateString(undefined, {
            weekday: "long",
            month: "short",
            day: "numeric",
          })}
        </h2>
        {selectedItems.length === 0 && <p className="text-sm text-slate-500">Nothing to start.</p>}
        {selectedItems.map((item) => (
          <Link
            key={item.id}
            href={`/assignment/${item.id}`}
            className={`block rounded-xl border-l-4 bg-slate-900 p-3 ${urgencyClass(item.due_at)}`}
          >
            <p className="text-xs uppercase text-slate-400">
              {item.course_name}
              {item.kind === "event" && (
                <span className="ml-2 rounded bg-slate-800 px-1.5 py-0.5 text-[10px] tracking-wide text-slate-400">
                  class
                </span>
              )}
            </p>
            <p className="font-medium">{item.name}</p>
            <p className="text-xs text-slate-500">Due {formatDateTime(item.due_at)}</p>
          </Link>
        ))}
      </section>
    </div>
  );
}
