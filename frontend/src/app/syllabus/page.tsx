"use client";

import { useEffect, useMemo, useState } from "react";

import { api, type Course } from "@/lib/api";

function stripHtml(html: string | null | undefined): string {
  if (!html) return "";
  return html
    .replace(/<br\s*\/?>/gi, "\n")
    .replace(/<\/(p|div|li|h[1-6])>/gi, "\n")
    .replace(/<[^>]+>/g, "")
    .replace(/&nbsp;/g, " ")
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

export default function SyllabusPage() {
  const [courses, setCourses] = useState<Course[]>([]);
  const [query, setQuery] = useState("");
  const [openId, setOpenId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);

  function replaceCourse(updated: Course) {
    setCourses((current) => current.map((c) => (c.id === updated.id ? updated : c)));
  }

  async function run(courseId: number, action: () => Promise<Course>) {
    setBusyId(courseId);
    setError(null);
    try {
      replaceCourse(await action());
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setBusyId(null);
    }
  }

  useEffect(() => {
    api
      .syllabi()
      .then(setCourses)
      .catch((err: unknown) =>
        setError(err instanceof Error ? err.message : "Failed to load syllabi"),
      );
  }, []);

  const results = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return courses
      .map((course) => ({ course, text: stripHtml(course.syllabus_body) }))
      .filter(
        ({ course, text }) =>
          !needle ||
          course.name.toLowerCase().includes(needle) ||
          text.toLowerCase().includes(needle),
      );
  }, [courses, query]);

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-bold">Syllabi</h1>
      <input
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        placeholder="Search syllabus text…"
        className="w-full rounded-lg border border-slate-800 bg-slate-900 px-3 py-2 text-sm outline-none focus:border-sky-500"
      />

      {error && <p className="text-sm text-red-300">{error}</p>}
      {results.length === 0 && <p className="text-sm text-slate-500">No matches.</p>}

      {results.map(({ course, text }) => (
        <div key={course.id} className="rounded-xl border border-slate-800 bg-slate-900">
          <button
            onClick={() => setOpenId(openId === course.id ? null : course.id)}
            className="flex w-full items-center justify-between p-4 text-left"
          >
            <div>
              <p className="font-semibold">{course.name}</p>
              <p className="text-xs text-slate-500">
                {course.course_code ?? "—"}
                {course.term ? ` · ${course.term}` : ""}
              </p>
            </div>
            <span className="text-slate-500">{openId === course.id ? "−" : "+"}</span>
          </button>
          {openId === course.id && (
            <div className="space-y-3 border-t border-slate-800 p-4">
              <div className="flex flex-wrap items-center gap-3 text-xs text-slate-400">
                <label className="cursor-pointer rounded-lg border border-slate-700 px-3 py-2">
                  {course.syllabus_body ? "Replace file" : "Upload syllabus"}
                  <input
                    type="file"
                    accept=".pdf,.docx,.txt,.md,.html"
                    className="hidden"
                    disabled={busyId === course.id}
                    onChange={(event) => {
                      const file = event.target.files?.[0];
                      event.target.value = "";
                      if (file) void run(course.id, () => api.uploadSyllabus(course.id, file));
                    }}
                  />
                </label>
                {course.syllabus_body && (
                  <button
                    disabled={busyId === course.id}
                    onClick={() => void run(course.id, () => api.clearSyllabus(course.id))}
                    className="rounded-lg border border-slate-700 px-3 py-2"
                  >
                    Remove
                  </button>
                )}
                <span>PDF, Word (.docx), or text</span>
              </div>
              <pre className="whitespace-pre-wrap text-sm text-slate-300">
                {text || "No syllabus yet — upload the file your professor handed out."}
              </pre>
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
