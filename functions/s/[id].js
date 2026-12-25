function escHtml(s) {
  return String(s || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function safeJsonScript(obj) {
  return JSON.stringify(obj)
    .replace(/</g, '\\u003c')
    .replace(/>/g, '\\u003e')
    .replace(/&/g, '\\u0026')
    .replace(/\u2028/g, '\\u2028')
    .replace(/\u2029/g, '\\u2029');
}

export async function onRequestGet({ params, request, env }) {
  const id = String((params && params.id) || '').trim().toLowerCase();
  if (!env.SHARES || !/^[a-z0-9]{4,12}$/.test(id)) {
    return notFoundPage();
  }

  const record = await env.SHARES.get('s:' + id, 'json');
  if (!record || !record.data) {
    return notFoundPage();
  }

  const url = new URL(request.url);
  const origin = url.origin;
  const targetHtml = record.kind === 'album' ? '/album.html' : '/card.html';

  const assetResp = await env.ASSETS.fetch(new Request(new URL(targetHtml, origin)));
  if (!assetResp.ok) return notFoundPage();
  let html = await assetResp.text();

  const title = record.title || (record.kind === 'album' ? '精选多图画册' : '送给你的一张互动贺卡');
  const desc = record.desc || (record.kind === 'album' ? '点击打开浏览精心排布的多图展墙' : '点击拆开火漆信封，翻看背面亲笔寄语');
  const coverNo = record.coverNo || (record.kind === 'album'
    ? (record.data.photos && record.data.photos[0] && record.data.photos[0].no) || '721'
    : record.data.no || '721');
  const hasCustomCover = record.kind === 'album'
    ? Boolean(record.data.photos && record.data.photos[0] && typeof record.data.photos[0].ci === 'string' && record.data.photos[0].ci.startsWith('data:image/'))
    : Boolean(typeof record.data.ci === 'string' && record.data.ci.startsWith('data:image/'));
  const ogImg = hasCustomCover
    ? `${origin}/api/og/${encodeURIComponent(id)}`
    : `${origin}/assets/full/${encodeURIComponent(coverNo)}.webp`;
  const pageUrl = `${origin}/s/${encodeURIComponent(id)}`;

  const metaInject = [
    `<meta name="description" content="${escHtml(desc)}">`,
    `<meta itemprop="name" content="${escHtml(title)}">`,
    `<meta itemprop="description" content="${escHtml(desc)}">`,
    `<meta itemprop="image" content="${escHtml(ogImg)}">`,
    `<meta property="og:type" content="website">`,
    `<meta property="og:url" content="${escHtml(pageUrl)}">`,
    `<meta property="og:title" content="${escHtml(title)}">`,
    `<meta property="og:description" content="${escHtml(desc)}">`,
    `<meta property="og:image" content="${escHtml(ogImg)}">`,
    `<meta property="og:image:width" content="857">`,
    `<meta property="og:image:height" content="1200">`,
    `<meta name="twitter:card" content="summary_large_image">`,
    `<meta name="twitter:title" content="${escHtml(title)}">`,
    `<meta name="twitter:description" content="${escHtml(desc)}">`,
    `<meta name="twitter:image" content="${escHtml(ogImg)}">`,
    `<script>window.__SHARED_RECORD__=${safeJsonScript({ id, shortUrl: pageUrl, ...record })};</script>`,
  ].join('\n');

  if (/<meta\s+charset=/i.test(html)) {
    html = html.replace(/(<meta\s+charset=[^>]*>)/i, '$1\n<base href="/">');
  } else {
    html = html.replace(/<head>/i, '<head>\n<base href="/">');
  }
  html = html.replace(/<title>[\s\S]*?<\/title>/i, `<title>${escHtml(title)}</title>`);
  html = html.replace('</head>', metaInject + '\n</head>');

  return new Response(html, {
    status: 200,
    headers: {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'public, max-age=60',
    },
  });
}

function notFoundPage() {
  return new Response(
    `<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>内容未找到</title>
    <style>body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#151314;color:#f5efe6;font-family:"PingFang SC","Microsoft YaHei",sans-serif;text-align:center;padding:24px}
    .box{max-width:380px;padding:30px;border-radius:16px;background:#1f1c1d;border:1px solid rgba(255,244,230,.12)}
    a{display:inline-block;margin-top:16px;padding:9px 20px;border-radius:999px;background:#d69364;color:#1a1412;text-decoration:none;font-weight:600}</style></head>
    <body><div class="box"><h2>这封信或画册没找到</h2><p style="color:#ada398;font-size:14px">链接可能已失效或拼写有误。</p><a href="/">回到全类型图库</a></div></body></html>`,
    { status: 404, headers: { 'Content-Type': 'text/html; charset=utf-8' } }
  );
}
