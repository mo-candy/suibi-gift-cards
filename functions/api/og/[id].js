function decodeBase64ToBytes(b64) {
  const bin = atob(b64);
  const len = bin.length;
  const bytes = new Uint8Array(len);
  for (let i = 0; i < len; i++) bytes[i] = bin.charCodeAt(i);
  return bytes;
}

export async function onRequestGet({ params, request, env }) {
  const id = String((params && params.id) || '').trim().toLowerCase();
  const origin = new URL(request.url).origin;

  if (!env.SHARES || !/^[a-z0-9]{4,12}$/.test(id)) {
    return Response.redirect(`${origin}/assets/full/721.webp`, 302);
  }

  const record = await env.SHARES.get('s:' + id, 'json');
  if (!record || !record.data) {
    return Response.redirect(`${origin}/assets/full/721.webp`, 302);
  }

  let dataUri = '';
  if (record.kind === 'album') {
    const first = Array.isArray(record.data.photos) ? record.data.photos[0] : null;
    if (first && typeof first.ci === 'string') dataUri = first.ci;
  } else if (typeof record.data.ci === 'string') {
    dataUri = record.data.ci;
  }

  const m = /^data:(image\/(?:webp|jpeg|jpg|png));base64,([A-Za-z0-9+/=]+)$/.exec(dataUri);
  if (m) {
    try {
      const mime = m[1] === 'image/jpg' ? 'image/jpeg' : m[1];
      const bytes = decodeBase64ToBytes(m[2]);
      return new Response(bytes, {
        status: 200,
        headers: {
          'Content-Type': mime,
          'Cache-Control': 'public, max-age=86400',
          'X-Content-Type-Options': 'nosniff',
        },
      });
    } catch {}
  }

  const coverNo = record.coverNo || (record.kind === 'album'
    ? (record.data.photos && record.data.photos[0] && record.data.photos[0].no) || '721'
    : record.data.no || '721');
  return Response.redirect(`${origin}/assets/full/${encodeURIComponent(coverNo)}.webp`, 302);
}
