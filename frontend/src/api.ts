import type {
  ReviewList,
  Session,
  SessionSummary,
  VerificationStatus,
} from "./types";

async function jsonOrThrow<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail ?? detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  async listSessions(): Promise<SessionSummary[]> {
    return jsonOrThrow(await fetch("/api/sessions"));
  },

  async createSession(
    files: File[],
    axis?: string,
    model?: string,
  ): Promise<{ session_id: string }> {
    const form = new FormData();
    files.forEach((f) => form.append("files", f));
    const params = new URLSearchParams();
    if (axis) params.set("axis", axis);
    if (model) params.set("model", model);
    const qs = params.toString() ? `?${params.toString()}` : "";
    return jsonOrThrow(
      await fetch(`/api/sessions${qs}`, { method: "POST", body: form }),
    );
  },

  async getSession(id: string): Promise<Session> {
    return jsonOrThrow(await fetch(`/api/sessions/${id}`));
  },

  async setAxis(id: string, axis: string): Promise<Session> {
    return jsonOrThrow(
      await fetch(`/api/sessions/${id}/axis`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ axis }),
      }),
    );
  },

  async getReviewList(id: string): Promise<ReviewList> {
    return jsonOrThrow(await fetch(`/api/sessions/${id}/review`));
  },

  async verifyRelation(
    sessionId: string,
    relationId: string,
    status: VerificationStatus,
  ): Promise<{ relation_id: string; status: string }> {
    return jsonOrThrow(
      await fetch(
        `/api/sessions/${sessionId}/relations/${relationId}/verify`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ status }),
        },
      ),
    );
  },

  async deleteSession(id: string): Promise<void> {
    await fetch(`/api/sessions/${id}`, { method: "DELETE" });
  },
};
