export type Assignment = {
  id: number;
  canvas_assignment_id: number | null;
  source: "canvas_api" | "ics" | "manual";
  /** "event" items (class meetings) show on the calendar but are never to-dos. */
  kind: "assignment" | "event";
  manually_completed: boolean;
  course_id: number;
  course_name: string;
  name: string;
  description: string | null;
  due_at: string | null;
  buffered_due_at: string | null;
  buffer_days: number;
  points_possible: number | null;
  html_url: string | null;
  submission_status: string;
};

export type Brief = {
  generated_for: string;
  buffer_days: number;
  items: Assignment[];
};

export type Course = {
  id: number;
  canvas_course_id: number | null;
  name: string;
  course_code: string | null;
  term: string | null;
  buffer_days_override: number | null;
  syllabus_body?: string | null;
};

export type Settings = {
  buffer_days: number;
  notification_time: string;
  notifications_enabled: boolean;
  last_synced_at: string | null;
  ics_feed_configured: boolean;
  ics_feed_host: string | null;
  sync_source: "canvas_api" | "ics" | "manual";
};

/** Write-only field: the feed URL is stored server-side and never returned. */
export type SettingsUpdate = Partial<Settings> & { ics_feed_url?: string };

export type SyncResult = {
  courses: number;
  assignments: number;
  synced_at: string;
  source: string;
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${path}`, {
    cache: "no-store",
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(`${response.status}: ${detail.slice(0, 200)}`);
  }
  return (await response.json()) as T;
}

export const api = {
  today: () => request<Brief>("/brief/today"),
  upcoming: (days = 7) => request<Assignment[]>(`/brief/upcoming?days=${days}`),
  calendar: (start: string, end: string) =>
    request<Assignment[]>(`/calendar?start=${start}&end=${end}`),
  assignment: (id: number) => request<Assignment>(`/assignments/${id}`),
  courses: () => request<Course[]>("/courses"),
  syllabi: () => request<Course[]>("/courses/syllabi"),
  settings: () => request<Settings>("/settings"),
  updateSettings: (body: SettingsUpdate) =>
    request<Settings>("/settings", { method: "PATCH", body: JSON.stringify(body) }),
  setCourseBuffer: (courseId: number, bufferDays: number | null) =>
    request<Course>(`/courses/${courseId}/buffer`, {
      method: "PATCH",
      body: JSON.stringify({ buffer_days_override: bufferDays }),
    }),
  sync: () => request<SyncResult>("/sync", { method: "POST" }),
  setCompletion: (id: number, manuallyCompleted: boolean) =>
    request<Assignment>(`/assignments/${id}/completion`, {
      method: "PATCH",
      body: JSON.stringify({ manually_completed: manuallyCompleted }),
    }),
  importCsv: async (file: File): Promise<{ imported: number }> => {
    const body = new FormData();
    body.append("file", file);
    const response = await fetch("/api/import/csv", { method: "POST", body });
    if (!response.ok) {
      throw new Error(`${response.status}: ${(await response.text()).slice(0, 200)}`);
    }
    return (await response.json()) as { imported: number };
  },
  uploadSyllabus: async (courseId: number, file: File): Promise<Course> => {
    const body = new FormData();
    body.append("file", file);
    const response = await fetch(`/api/courses/${courseId}/syllabus`, { method: "POST", body });
    if (!response.ok) {
      throw new Error(`${response.status}: ${(await response.text()).slice(0, 200)}`);
    }
    return (await response.json()) as Course;
  },
  clearSyllabus: (courseId: number) =>
    request<Course>(`/courses/${courseId}/syllabus`, { method: "DELETE" }),
  pushConfig: () => request<{ public_key: string; configured: boolean }>("/push/config"),
  subscribePush: (subscription: PushSubscriptionJSON) =>
    request<{ status: string }>("/push/subscribe", {
      method: "POST",
      body: JSON.stringify(subscription),
    }),
  unsubscribePush: (endpoint: string) =>
    request<{ status: string }>("/push/unsubscribe", {
      method: "POST",
      body: JSON.stringify({ endpoint }),
    }),
};
