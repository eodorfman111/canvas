"use client";

import { useEffect, useState } from "react";

import { api, type Course, type Settings, type SettingsUpdate } from "@/lib/api";
import { disablePush, enablePush, pushSupported } from "@/lib/push";

export default function SettingsPage() {
  const [settings, setSettings] = useState<Settings | null>(null);
  const [courses, setCourses] = useState<Course[]>([]);
  const [status, setStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [feedUrl, setFeedUrl] = useState("");

  useEffect(() => {
    Promise.all([api.settings(), api.courses()])
      .then(([loadedSettings, loadedCourses]) => {
        setSettings(loadedSettings);
        setCourses(loadedCourses);
      })
      .catch((err: unknown) =>
        setError(err instanceof Error ? err.message : "Failed to load settings"),
      );
  }, []);

  async function patch(body: SettingsUpdate) {
    try {
      setSettings(await api.updateSettings(body));
      setStatus("Saved");
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed");
    }
  }

  async function saveFeedUrl(url: string) {
    await patch({ ics_feed_url: url });
    // The URL is a secret; keep it out of component state once it is stored server-side.
    setFeedUrl("");
    const refreshed = await api.settings();
    setSettings(refreshed);
    setCourses(await api.courses());
  }

  async function importCsv(file: File) {
    try {
      const { imported } = await api.importCsv(file);
      setStatus(`Imported ${imported} assignment${imported === 1 ? "" : "s"}`);
      setCourses(await api.courses());
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Import failed");
    }
  }

  async function syncNow() {
    try {
      await api.sync();
      setSettings(await api.settings());
      setCourses(await api.courses());
      setStatus("Synced");
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sync failed");
    }
  }

  async function patchCourse(courseId: number, value: string) {
    const override = value === "" ? null : Number(value);
    try {
      const updated = await api.setCourseBuffer(courseId, override);
      setCourses((prev) => prev.map((c) => (c.id === updated.id ? updated : c)));
      setStatus("Saved");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed");
    }
  }

  async function toggleNotifications(enabled: boolean) {
    await patch({ notifications_enabled: enabled });
    if (!pushSupported()) {
      setError("This browser does not support web push.");
      return;
    }
    try {
      if (enabled) {
        await enablePush();
      } else {
        await disablePush();
      }
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Push setup failed");
    }
  }

  if (!settings) {
    return <p className="text-slate-400">{error ?? "Loading…"}</p>;
  }

  return (
    <div className="space-y-8">
      <h1 className="text-2xl font-bold">Settings</h1>

      {error && (
        <p className="rounded-lg border border-red-800 bg-red-950 p-3 text-sm text-red-200">
          {error}
        </p>
      )}
      {status && !error && <p className="text-sm text-emerald-400">{status}</p>}

      <section className="space-y-3">
        <h2 className="font-semibold">Data source</h2>
        <p className="text-sm text-slate-500">
          No Canvas API token? Paste your private calendar feed URL (Canvas &rarr; Calendar &rarr;
          Calendar Feed). It is stored on the server and never sent back to this page.
        </p>
        <p className="text-sm">
          Currently syncing from:{" "}
          <span className="text-sky-400">
            {settings.sync_source === "canvas_api"
              ? "Canvas API token"
              : settings.sync_source === "ics"
                ? `calendar feed (${settings.ics_feed_host})`
                : "manual imports only"}
          </span>
        </p>
        <div className="flex gap-2">
          <input
            type="password"
            autoComplete="off"
            placeholder={
              settings.ics_feed_configured ? "Feed saved — paste to replace" : "https://…/feeds/…ics"
            }
            value={feedUrl}
            onChange={(event) => setFeedUrl(event.target.value)}
            className="min-w-0 flex-1 rounded-lg border border-slate-800 bg-slate-900 px-2 py-1 text-sm"
          />
          <button
            onClick={() => saveFeedUrl(feedUrl)}
            disabled={feedUrl.trim() === ""}
            className="rounded-lg bg-sky-600 px-3 py-1 text-sm font-medium disabled:opacity-50"
          >
            Save
          </button>
          {settings.ics_feed_configured && (
            <button
              onClick={() => saveFeedUrl("")}
              className="rounded-lg border border-slate-700 px-3 py-1 text-sm"
            >
              Clear
            </button>
          )}
        </div>
        <button onClick={syncNow} className="rounded-lg border border-slate-700 px-3 py-1 text-sm">
          Sync now
        </button>
      </section>

      <section className="space-y-3">
        <h2 className="font-semibold">Import CSV</h2>
        <p className="text-sm text-slate-500">
          One-time data drop for anything the feed misses. Columns:{" "}
          <code className="text-slate-400">course,name,due_at,points_possible,url</code>
        </p>
        <input
          type="file"
          accept=".csv,text/csv"
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (file) void importCsv(file);
            event.target.value = "";
          }}
          className="w-full text-sm text-slate-400 file:mr-3 file:rounded-lg file:border-0 file:bg-slate-800 file:px-3 file:py-1 file:text-sm file:text-slate-200"
        />
      </section>

      <section className="space-y-3">
        <div className="flex items-baseline justify-between">
          <h2 className="font-semibold">Default buffer</h2>
          <span className="text-sky-400">
            {settings.buffer_days} day{settings.buffer_days === 1 ? "" : "s"}
          </span>
        </div>
        <input
          type="range"
          min={0}
          max={14}
          value={settings.buffer_days}
          onChange={(event) =>
            setSettings({ ...settings, buffer_days: Number(event.target.value) })
          }
          onMouseUp={() => patch({ buffer_days: settings.buffer_days })}
          onTouchEnd={() => patch({ buffer_days: settings.buffer_days })}
          className="w-full accent-sky-500"
        />
        <p className="text-sm text-slate-500">
          Assignments appear in your brief this many days before they are actually due.
        </p>
      </section>

      <section className="space-y-3">
        <h2 className="font-semibold">Per-course overrides</h2>
        {courses.length === 0 && (
          <p className="text-sm text-slate-500">Sync from the Today tab to load your courses.</p>
        )}
        {courses.map((course) => (
          <div key={course.id} className="flex items-center justify-between gap-3">
            <span className="min-w-0 flex-1 truncate text-sm">{course.name}</span>
            <input
              type="number"
              min={0}
              max={60}
              placeholder={String(settings.buffer_days)}
              value={course.buffer_days_override ?? ""}
              onChange={(event) => patchCourse(course.id, event.target.value)}
              className="w-20 rounded-lg border border-slate-800 bg-slate-900 px-2 py-1 text-sm"
            />
          </div>
        ))}
      </section>

      <section className="space-y-3">
        <h2 className="font-semibold">Daily notification</h2>
        <label className="flex items-center justify-between">
          <span className="text-sm">Enabled</span>
          <input
            type="checkbox"
            checked={settings.notifications_enabled}
            onChange={(event) => toggleNotifications(event.target.checked)}
            className="h-5 w-5 accent-sky-500"
          />
        </label>
        <label className="flex items-center justify-between">
          <span className="text-sm">Time</span>
          <input
            type="time"
            value={settings.notification_time}
            onChange={(event) => patch({ notification_time: event.target.value })}
            className="rounded-lg border border-slate-800 bg-slate-900 px-2 py-1 text-sm"
          />
        </label>
      </section>

      <p className="text-xs text-slate-600">
        Last synced: {settings.last_synced_at ? `${settings.last_synced_at}Z` : "never"}
      </p>
    </div>
  );
}
