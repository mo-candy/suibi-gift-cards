const ALPHABET = 'abcdefghjkmnpqrstuvwxyz23456789';

function randomId(len = 6) {
  const buf = new Uint8Array(len);
  crypto.getRandomValues(buf);
  let out = '';
  for (let i = 0; i < len; i++) out += ALPHABET[buf[i] % ALPHABET.length];
  return out;
}

function jsonResp(obj, status = 200) {
  return new Response(JSON.stringify(obj), {
    status,
    headers: {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store',
      'Access-Control-Allow-Origin': '*',
    },
  });
}

function emptyEcho() {
  return { opens: 0, likes: 0, replies: [] };
}

async function readEcho(env, id) {
  try {
    const data = await env.SHARES.get('e:' + id, 'json');
    if (data && typeof data === 'object') {
      return {
        opens: Number(data.opens) || 0,
        likes: Number(data.likes) || 0,
        replies: Array.isArray(data.replies) ? data.replies : [],
      };
    }
  } catch {}
  return emptyEcho();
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
  if (!env.SHARES) return jsonResp({ ok: false, error: 'KV unavailable' }, 503);
  const url = new URL(request.url);

  // 批量拉取统计，供「我的记录」抽屉使用
  const idsParam = (url.searchParams.get('ids') || '').trim().toLowerCase();
  if (idsParam) {
    const ids = [...new Set(idsParam.split(',').map(s => s.trim()).filter(s => /^[a-z0-9]{4,12}$/.test(s)))].slice(0, 20);
    const entries = await Promise.all(ids.map(async id => {
      const e = await readEcho(env, id);
      return [id, { opens: e.opens, likes: e.likes, replyCount: e.replies.length }];
    }));
    return jsonResp({ ok: true, stats: Object.fromEntries(entries) });
  }

  const id = (url.searchParams.get('id') || '').trim().toLowerCase();
  if (!/^[a-z0-9]{4,12}$/.test(id)) return jsonResp({ ok: false, error: 'invalid id' }, 400);

  const echo = await readEcho(env, id);
  return jsonResp({ ok: true, id, ...echo });
}

export async function onRequestPost({ request, env }) {
  if (!env.SHARES) return jsonResp({ ok: false, error: 'KV unavailable' }, 503);

  let body;
  try {
    const text = await request.text();
    if (!text || text.length > 4000) return jsonResp({ ok: false, error: 'payload invalid' }, 400);
    body = JSON.parse(text);
  } catch {
    return jsonResp({ ok: false, error: 'invalid json' }, 400);
  }

  const id = String(body.id || '').trim().toLowerCase();
  const action = String(body.action || '').trim().toLowerCase();
  if (!/^[a-z0-9]{4,12}$/.test(id)) return jsonResp({ ok: false, error: 'invalid id' }, 400);
  if (!['open', 'like', 'reply'].includes(action)) return jsonResp({ ok: false, error: 'invalid action' }, 400);

  // 仅允许对已存在的真实短链记录写入回音，防止无效 key 污染 KV
  const shareExists = await env.SHARES.get('s:' + id);
  if (!shareExists) return jsonResp({ ok: false, error: 'share not found' }, 404);

  const echo = await readEcho(env, id);

  if (action === 'open') {
    echo.opens = Math.min(999999, echo.opens + 1);
  } else if (action === 'like') {
    echo.likes = Math.min(999999, echo.likes + 1);
  } else if (action === 'reply') {
    const cleanText = String(body.text || '').replace(/\r/g, '').trim().slice(0, 240);
    if (!cleanText) return jsonResp({ ok: false, error: 'empty reply' }, 400);
    const cleanFrom = String(body.from || '').replace(/[\r\n]/g, '').trim().slice(0, 24) || '收信人';
    echo.replies.unshift({
      id: randomId(6),
      from: cleanFrom,
      text: cleanText,
      ts: Date.now(),
    });
    if (echo.replies.length > 30) echo.replies = echo.replies.slice(0, 30);
  }

  await env.SHARES.put('e:' + id, JSON.stringify(echo));
  return jsonResp({ ok: true, id, ...echo });
}
