export async function getUser(id: string): Promise<Response> {
  return Response.json({ id });
}
