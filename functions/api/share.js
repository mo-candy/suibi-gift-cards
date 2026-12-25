const ALPHABET = 'abcdefghjkmnpqrstuvwxyz23456789';

function randomId(len = 6) {
  const buf = new Uint8Array(len);
  crypto.getRandomValues(buf);
  let out = '';
  for (let i = 0; i < len; i++) out += ALPHABET[buf[i] % ALPHABET.length];
  return out;
}

function jsonResp(obj, status = 200, extraHeaders = {}) {
  return new Response(JSON.stringify(obj), {
    status,
    headers: {
      'Content-Type': 'application/json; charset=utf-8',
      'Access-Control-Allow-Origin': '*',
      ...extraHeaders,
    },
  });
}

export async function onRequestOptions() {
  return new Response(null, {
    status: 204,
    headers: {
      'Access-Control-Allow-Origin': '*',
      'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
      'Access-Control-Allow-Headers': 'Content-Type',
    },
  });
}

export async function onRequestGet({ request, env }) {
  if (!env.SHARES) return jsonResp({ ok: false, error: 'KV binding SHARES unavailable' }, 503);
  const url = new URL(request.url);
  const id = (url.searchParams.get('id') || '').trim().toLowerCase();
  if (!/^[a-z0-9]{4,12}$/.test(id)) return jsonResp({ ok: false, error: 'invalid id' }, 400);
  const raw = await env.SHARES.get('s:' + id);
  if (!raw) return jsonResp({ ok: false, error: 'not found' }, 404);
  return new Response(raw, {
    status: 200,
    headers: {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'public, max-age=300',
    },
  });
}

export async function onRequestPost({ request, env }) {
  if (!env.SHARES) return jsonResp({ ok: false, error: 'KV binding SHARES unavailable' }, 503);
  let bodyText = '';
  try {
    bodyText = await request.text();
  } catch {
    return jsonResp({ ok: false, error: 'failed to read body' }, 400);
  }
  if (!bodyText || bodyText.length > 260000) {
    return jsonResp({ ok: false, error: 'payload too large (max 250KB)' }, 413);
  }

  let body;
  try {
    body = JSON.parse(bodyText);
  } catch {
    return jsonResp({ ok: false, error: 'invalid json' }, 400);
  }

  const kind = body.kind === 'album' ? 'album' : 'card';
  if (!body.data || typeof body.data !== 'object') {
    return jsonResp({ ok: false, error: 'missing data' }, 400);
  }

  const record = {
    kind,
    title: String(body.title || (kind === 'album' ? '精选多图画册' : '送给你的一张互动贺卡')).slice(0, 60),
    desc: String(body.desc || '点击打开查看完整互动内容').slice(0, 140),
    coverNo: String(body.coverNo || '').replace(/[^a-zA-Z0-9_-]/g, '').slice(0, 16),
    createdAt: Date.now(),
    data: body.data,
  };

  let id = '';
  for (let attempt = 0; attempt < 6; attempt++) {
    const cand = randomId(6);
    const exists = await env.SHARES.get('s:' + cand);
    if (!exists) {
      id = cand;
      break;
    }
  }
  if (!id) id = randomId(8);

  await env.SHARES.put('s:' + id, JSON.stringify(record));
  const origin = new URL(request.url).origin;
  return jsonResp({
    ok: true,
    id,
    shortUrl: `${origin}/s/${id}`,
  });
}
