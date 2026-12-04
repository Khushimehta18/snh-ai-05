export type Health = { status: string; llm_provider: string };

export async function fetchHealth(fetchFn: typeof fetch = fetch): Promise<Health> {
  const response = await fetchFn("/health");
  if (!response.ok) {
    throw new Error(`Backend returned ${response.status}`);
  }
  return (await response.json()) as Health;
}
