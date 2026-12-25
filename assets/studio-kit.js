/* SuibiKit v1 — 零依赖共用交互模块：WebAudio 柔和伴奏、密语/定时锁、KV 回音留言墙、本地草稿与记录箱、PWA 注册 */
(function (global) {
  'use strict';

  function escHtml(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;')
      .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  function normAnswer(s) {
    return String(s || '').trim().toLowerCase()
      .replace(/[\s\u3000,，。.!！?？:：;；\-_~～'"“”‘’()（）]/g, '');
  }

  function fmtTime(ts) {
    try {
      const d = new Date(Number(ts) || Date.now());
      const p = n => String(n).padStart(2, '0');
      return `${d.getMonth() + 1}/${d.getDate()} ${p(d.getHours())}:${p(d.getMinutes())}`;
    } catch { return ''; }
  }

  /* ================= 1. WebAudio 柔和八音盒与氛围伴奏 ================= */
  const BGM_TRACKS = {
    musicbox: {
      name: '暖光八音盒',
      stepMs: 560,
      // C 大调五声温和旋律（频率 Hz，0 为休止）
      notes: [523.25, 659.25, 783.99, 659.25, 880.0, 783.99, 659.25, 0,
              587.33, 659.25, 783.99, 1046.5, 880.0, 783.99, 659.25, 0],
      bass:  [261.63, 0, 0, 0, 220.0, 0, 0, 0, 174.61, 0, 0, 0, 196.0, 0, 0, 0],
    },
    rainy: {
      name: '晴空慢调',
      stepMs: 680,
      notes: [392.0, 523.25, 659.25, 783.99, 659.25, 587.33, 523.25, 0,
              440.0, 523.25, 659.25, 880.0, 783.99, 659.25, 587.33, 0],
      bass:  [174.61, 0, 0, 0, 196.0, 0, 0, 0, 220.0, 0, 0, 0, 196.0, 0, 0, 0],
    },
    night: {
      name: '星空摇篮曲',
      stepMs: 640,
      notes: [392.0, 493.88, 587.33, 783.99, 659.25, 587.33, 493.88, 0,
              329.63, 493.88, 587.33, 659.25, 587.33, 493.88, 392.0, 0],
      bass:  [196.0, 0, 0, 0, 164.81, 0, 0, 0, 130.81, 0, 0, 0, 146.83, 0, 0, 0],
    },
  };

  let audioCtx = null;
  let bgmTimer = 0;
  let bgmStep = 0;
  let bgmActiveTrack = '';
  const bgmListeners = new Set();

  function ensureCtx() {
    try {
      const AC = global.AudioContext || global.webkitAudioContext;
      if (!AC) return null;
      audioCtx = audioCtx || new AC();
      if (audioCtx.state === 'suspended') audioCtx.resume();
      return audioCtx;
    } catch { return null; }
  }

  function playBell(ctx, freq, startTime, peak, dur, wave) {
    if (!ctx || !freq) return;
    const osc = ctx.createOscillator();
    const osc2 = ctx.createOscillator();
    const g = ctx.createGain();
    const g2 = ctx.createGain();
    osc.type = wave || 'sine';
    osc2.type = 'triangle';
    osc.frequency.setValueAtTime(freq, startTime);
    osc2.frequency.setValueAtTime(freq * 2, startTime);

    g.gain.setValueAtTime(0.0001, startTime);
    g.gain.exponentialRampToValueAtTime(peak, startTime + 0.025);
    g.gain.exponentialRampToValueAtTime(0.0001, startTime + dur);

    g2.gain.setValueAtTime(0.0001, startTime);
    g2.gain.exponentialRampToValueAtTime(peak * 0.22, startTime + 0.02);
    g2.gain.exponentialRampToValueAtTime(0.0001, startTime + dur * 0.65);

    osc.connect(g); g.connect(ctx.destination);
    osc2.connect(g2); g2.connect(ctx.destination);
    osc.start(startTime); osc.stop(startTime + dur + 0.05);
    osc2.start(startTime); osc2.stop(startTime + dur + 0.05);
  }

  function notifyBgm() {
    bgmListeners.forEach(fn => { try { fn(Boolean(bgmTimer), bgmActiveTrack); } catch {} });
  }

  const AudioEngine = {
    TRACKS: BGM_TRACKS,
    playChime(kind) {
      const ctx = ensureCtx();
      if (!ctx) return;
      const now = ctx.currentTime;
      const seq = kind === 'open' ? [392.0, 523.25, 659.25, 783.99, 1046.5]
        : kind === 'unlock' ? [440.0, 554.37, 659.25, 880.0]
        : kind === 'like' ? [587.33, 880.0]
        : kind === 'flip-back' ? [659.25, 523.25, 392.0]
        : [523.25, 659.25, 783.99, 1046.5];
      seq.forEach((f, i) => playBell(ctx, f, now + i * 0.075, 0.048, 0.85, 'sine'));
    },
    startBgm(trackKey) {
      const key = BGM_TRACKS[trackKey] ? trackKey : 'musicbox';
      if (trackKey === 'off') { this.stopBgm(); return false; }
      const ctx = ensureCtx();
      if (!ctx) return false;
      this.stopBgm(true);
      bgmActiveTrack = key;
      bgmStep = 0;
      const t = BGM_TRACKS[key];
      const tick = () => {
        if (!audioCtx || audioCtx.state === 'closed') return;
        const now = audioCtx.currentTime;
        const n = t.notes[bgmStep % t.notes.length];
        const b = t.bass[bgmStep % t.bass.length];
        if (n) playBell(audioCtx, n, now, 0.026, 1.35, 'sine');
        if (b) playBell(audioCtx, b, now, 0.016, 1.8, 'sine');
        bgmStep++;
      };
      tick();
      bgmTimer = setInterval(tick, t.stepMs);
      notifyBgm();
      return true;
    },
    stopBgm(silent) {
      if (bgmTimer) { clearInterval(bgmTimer); bgmTimer = 0; }
      if (!silent) { bgmActiveTrack = ''; notifyBgm(); }
    },
    toggleBgm(preferredTrack) {
      if (bgmTimer) { this.stopBgm(); return false; }
      const t = (preferredTrack && preferredTrack !== 'off') ? preferredTrack : 'musicbox';
      return this.startBgm(t);
    },
    isPlaying() { return Boolean(bgmTimer); },
    onChange(fn) { bgmListeners.add(fn); return () => bgmListeners.delete(fn); },
  };
  global.addEventListener('pagehide', () => AudioEngine.stopBgm());

  /* ================= 2. 密语暗号 & 定时拆封解锁门 ================= */
  const Gate = {
    check(cfg) {
      const unlockAt = Number(cfg && cfg.unlockAt) || 0;
      const lockA = normAnswer(cfg && cfg.lockA);
      const now = Date.now();
      const needTime = unlockAt > now + 1000;
      const needPass = Boolean(lockA);
      return { locked: needTime || needPass, needTime, needPass, remainMs: Math.max(0, unlockAt - now), unlockAt };
    },
    mount(opts) {
      const cfg = opts.cfg || {};
      const status = this.check(cfg);
      if (!status.locked) {
        if (opts.onUnlock) opts.onUnlock(false);
        return null;
      }

      const old = document.getElementById('skGateOverlay');
      if (old) old.remove();

      const el = document.createElement('div');
      el.id = 'skGateOverlay';
      el.className = 'sk-gate';

      const title = opts.title || '有一份心意正在等你拆封';
      const cover = opts.cover || '';
      const qText = (cfg.lockQ || '').trim() || '请输入对方告诉你的专属密语暗号';
      const targetAns = normAnswer(cfg.lockA);

      el.innerHTML = `
        <div class="sk-gate-bg" style="${cover ? `background-image:url('${escHtml(cover)}')` : ''}"></div>
        <div class="sk-gate-card" id="skGateCard">
          <div class="sk-gate-icon">${status.needTime ? '⏳' : '🔐'}</div>
          <h2 class="sk-gate-title">${escHtml(title)}</h2>
          <p class="sk-gate-sub">${status.needTime && status.needPass ? '这份礼物设了定时开启与专属密语暗号'
            : status.needTime ? '还没到约定的拆封时刻，静候时光揭晓' : '答对专属暗号，即可拆封这份心意'}</p>
          ${status.needTime ? `
            <div class="sk-timer-box" id="skTimerBox">
              <div class="sk-timer-label">距约定开启时刻（${escHtml(new Date(status.unlockAt).toLocaleString('zh-CN', { hour12: false }))}）还剩</div>
              <div class="sk-timer-grid">
                <div class="sk-timer-cell"><b id="skTd">00</b><span>天</span></div>
                <div class="sk-timer-cell"><b id="skTh">00</b><span>时</span></div>
                <div class="sk-timer-cell"><b id="skTm">00</b><span>分</span></div>
                <div class="sk-timer-cell"><b id="skTs">00</b><span>秒</span></div>
              </div>
            </div>
          ` : ''}
          ${status.needPass ? `
            <div class="sk-pass-box" id="skPassBox">
              <div class="sk-pass-q">💬 暗号提示：${escHtml(qText)}</div>
              <div class="sk-pass-row">
                <input id="skPassInput" type="text" placeholder="输入暗号答案…" autocomplete="off">
                <button type="button" id="skPassBtn">解锁</button>
              </div>
              <div class="sk-gate-err" id="skPassErr"></div>
            </div>
          ` : ''}
          ${opts.allowSkip ? '<button type="button" class="sk-gate-skip" id="skGateSkip">（创作者预览：跳过解锁测试）</button>' : ''}
        </div>`;

      document.body.appendChild(el);

      let timerId = 0;
      let timePassed = !status.needTime;
      let passPassed = !status.needPass;

      function finish(playSfx) {
        if (timerId) { clearInterval(timerId); timerId = 0; }
        if (playSfx) AudioEngine.playChime('unlock');
        el.classList.add('hide');
        setTimeout(() => el.remove(), 460);
        if (opts.onUnlock) opts.onUnlock(true);
      }

      function tryUnlockPass() {
        const inp = el.querySelector('#skPassInput');
        const err = el.querySelector('#skPassErr');
        const card = el.querySelector('#skGateCard');
        const val = normAnswer(inp ? inp.value : '');
        if (!val) {
          if (err) err.textContent = '请先输入暗号再点解锁';
          return;
        }
        if (val === targetAns) {
          passPassed = true;
          if (err) err.textContent = '';
          if (timePassed) {
            finish(true);
          } else {
            const pb = el.querySelector('#skPassBox');
            if (pb) pb.innerHTML = '<div class="sk-pass-q" style="text-align:center;color:#9be2b4;border-color:rgba(155,226,180,.4)">✓ 暗号已验证通过，等待倒计时结束自动开启</div>';
          }
        } else {
          if (err) err.textContent = '暗号好像不太对，再想一想提示哦';
          if (card) {
            card.classList.remove('shake');
            void card.offsetWidth;
            card.classList.add('shake');
          }
        }
      }

      if (status.needPass) {
        const btn = el.querySelector('#skPassBtn');
        const inp = el.querySelector('#skPassInput');
        if (btn) btn.onclick = tryUnlockPass;
        if (inp) inp.addEventListener('keydown', e => { if (e.key === 'Enter') tryUnlockPass(); });
        setTimeout(() => { try { inp && inp.focus(); } catch {} }, 120);
      }

      if (status.needTime) {
        const updateClock = () => {
          const left = Math.max(0, status.unlockAt - Date.now());
          const d = Math.floor(left / 86400000);
          const h = Math.floor((left % 86400000) / 3600000);
          const m = Math.floor((left % 3600000) / 60000);
          const s = Math.floor((left % 60000) / 1000);
          const p = n => String(n).padStart(2, '0');
          const ed = el.querySelector('#skTd'), eh = el.querySelector('#skTh'), em = el.querySelector('#skTm'), es = el.querySelector('#skTs');
          if (ed) ed.textContent = p(d);
          if (eh) eh.textContent = p(h);
          if (em) em.textContent = p(m);
          if (es) es.textContent = p(s);
          if (left <= 0) {
            timePassed = true;
            if (timerId) { clearInterval(timerId); timerId = 0; }
            if (passPassed) finish(true);
            else {
              const tb = el.querySelector('#skTimerBox');
              if (tb) tb.innerHTML = '<div class="sk-timer-label" style="margin:0;color:#9be2b4">✓ 已到开启时间，输入下方暗号即可拆封</div>';
            }
          }
        };
        updateClock();
        timerId = setInterval(updateClock, 1000);
      }

      const skipBtn = el.querySelector('#skGateSkip');
      if (skipBtn) skipBtn.onclick = () => finish(false);
      return el;
    },
  };

  /* ================= 3. KV 回音留言墙与点心 ================= */
  const Echo = {
    mount(shareId, opts) {
      if (!shareId || !global.location.protocol.startsWith('http')) return null;
      const oldFab = document.getElementById('skEchoFab');
      const oldMask = document.getElementById('skEchoMask');
      if (oldFab) oldFab.remove();
      if (oldMask) oldMask.remove();

      const toast = (opts && opts.toast) || (() => {});
      let state = { opens: 0, likes: 0, replies: [] };
      const likedKey = 'suibi_liked_' + shareId;
      const openedKey = 'suibi_opened_' + shareId;
      let hasLiked = false;
      try { hasLiked = localStorage.getItem(likedKey) === '1'; } catch {}

      const fab = document.createElement('button');
      fab.type = 'button';
      fab.id = 'skEchoFab';
      fab.className = 'sk-echo-fab';
      fab.innerHTML = '<span>💌 留一句回音</span><span class="cnt" id="skEchoFabCnt">♥ 0 · 0 条</span>';
      document.body.appendChild(fab);

      const mask = document.createElement('div');
      mask.id = 'skEchoMask';
      mask.className = 'sk-drawer-mask';
      mask.innerHTML = `
        <div class="sk-drawer" role="dialog" aria-label="回音留言墙">
          <div class="sk-drawer-head">
            <h3>💌 拆封回音墙</h3>
            <button type="button" class="sk-drawer-close" id="skEchoClose">×</button>
          </div>
          <div class="sk-drawer-body">
            <div class="sk-stat-strip">
              <div class="sk-stat-box"><b id="skEOpens">0</b><span>拆封浏览</span></div>
              <div class="sk-stat-box"><b id="skELikes">0</b><span>收到心动</span></div>
              <div class="sk-stat-box"><b id="skEReplies">0</b><span>温暖回音</span></div>
            </div>
            <button type="button" class="sk-like-btn${hasLiked ? ' done' : ''}" id="skLikeBtn">
              ${hasLiked ? '♥ 已送出一颗心' : '♡ 送一颗心给发信人'}
            </button>
            <div class="sk-reply-form">
              <input id="skReplyFrom" type="text" maxlength="24" placeholder="你的称呼（选填，如：收到信的小林）">
              <textarea id="skReplyText" rows="3" maxlength="240" placeholder="写一句回音贴纸给发信人，TA 重开同一条链接就能看到…"></textarea>
              <button type="button" class="sk-reply-submit" id="skReplySubmit">发送回音贴纸</button>
            </div>
            <div class="sk-reply-list" id="skReplyList"></div>
          </div>
        </div>`;
      document.body.appendChild(mask);

      function render() {
        const cntEl = document.getElementById('skEchoFabCnt');
        if (cntEl) cntEl.textContent = `♥ ${state.likes} · ${state.replies.length} 条`;
        const eo = document.getElementById('skEOpens');
        const el = document.getElementById('skELikes');
        const er = document.getElementById('skEReplies');
        if (eo) eo.textContent = String(state.opens);
        if (el) el.textContent = String(state.likes);
        if (er) er.textContent = String(state.replies.length);

        const list = document.getElementById('skReplyList');
        if (!list) return;
        if (!state.replies.length) {
          list.innerHTML = '<div class="sk-empty">还没有回音贴纸，留下第一句暖心回复吧。</div>';
          return;
        }
        list.innerHTML = state.replies.map(r => `
          <div class="sk-note">
            <div class="sk-note-top"><b>${escHtml(r.from || '收信人')}</b><span>${escHtml(fmtTime(r.ts))}</span></div>
            <p class="sk-note-text">${escHtml(r.text)}</p>
          </div>`).join('');
      }

      async function load(recordOpen) {
        try {
          if (recordOpen) {
            const resp = await fetch('/api/echo', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ id: shareId, action: 'open' }),
            });
            const j = await resp.json();
            if (j && j.ok) { state = { opens: j.opens, likes: j.likes, replies: j.replies || [] }; render(); return; }
          }
          const resp = await fetch('/api/echo?id=' + encodeURIComponent(shareId));
          const j = await resp.json();
          if (j && j.ok) { state = { opens: j.opens, likes: j.likes, replies: j.replies || [] }; render(); }
        } catch {}
      }

      let shouldCountOpen = false;
      try {
        if (!sessionStorage.getItem(openedKey)) {
          sessionStorage.setItem(openedKey, '1');
          shouldCountOpen = true;
        }
      } catch {}
      load(shouldCountOpen);

      fab.onclick = () => { mask.classList.add('on'); load(false); };
      mask.querySelector('#skEchoClose').onclick = () => mask.classList.remove('on');
      mask.addEventListener('click', e => { if (e.target === mask) mask.classList.remove('on'); });

      const likeBtn = mask.querySelector('#skLikeBtn');
      likeBtn.onclick = async () => {
        if (hasLiked) { toast('已经送过一颗心啦'); return; }
        hasLiked = true;
        try { localStorage.setItem(likedKey, '1'); } catch {}
        likeBtn.classList.add('done');
        likeBtn.textContent = '♥ 已送出一颗心';
        AudioEngine.playChime('like');
        try {
          const resp = await fetch('/api/echo', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ id: shareId, action: 'like' }),
          });
          const j = await resp.json();
          if (j && j.ok) { state = { opens: j.opens, likes: j.likes, replies: j.replies || [] }; render(); }
          toast('已送出一颗心 ♥');
        } catch {}
      };

      const submitBtn = mask.querySelector('#skReplySubmit');
      submitBtn.onclick = async () => {
        const fromInp = mask.querySelector('#skReplyFrom');
        const textInp = mask.querySelector('#skReplyText');
        const txt = (textInp.value || '').trim();
        if (!txt) { toast('先写一句回音再发送吧'); textInp.focus(); return; }
        submitBtn.disabled = true;
        submitBtn.textContent = '发送中…';
        try {
          const resp = await fetch('/api/echo', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ id: shareId, action: 'reply', from: fromInp.value.trim(), text: txt }),
          });
          const j = await resp.json();
          if (j && j.ok) {
            state = { opens: j.opens, likes: j.likes, replies: j.replies || [] };
            textInp.value = '';
            AudioEngine.playChime('like');
            render();
            toast('回音贴纸已送达 💌');
          } else {
            toast('发送失败，请稍后重试');
          }
        } catch {
          toast('网络异常，稍后再试');
        } finally {
          submitBtn.disabled = false;
          submitBtn.textContent = '发送回音贴纸';
        }
      };

      return { fab, mask, refresh: () => load(false) };
    },
  };

  /* ================= 4. 本地草稿箱 & 我的已发记录箱 ================= */
  const REC_KEY = 'suibi_records_v1';
  const DRAFT_PREFIX = 'suibi_draft_v1_';

  const Vault = {
    saveDraft(kind, data) {
      try {
        const copy = JSON.parse(JSON.stringify(data));
        // 避免超长 base64 本地图片撑爆 localStorage
        if (copy.customImg && copy.customImg.length > 160000) copy.customImg = '';
        if (Array.isArray(copy.photos)) {
          copy.photos = copy.photos.map(p => (p && p.ci && p.ci.length > 90000) ? { ...p, ci: '' } : p).filter(p => p && (p.no || p.ci));
        }
        localStorage.setItem(DRAFT_PREFIX + kind, JSON.stringify({ ts: Date.now(), data: copy }));
      } catch {}
    },
    loadDraft(kind) {
      try {
        const raw = localStorage.getItem(DRAFT_PREFIX + kind);
        if (!raw) return null;
        const parsed = JSON.parse(raw);
        return (parsed && parsed.data) ? parsed : null;
      } catch { return null; }
    },
    clearDraft(kind) {
      try { localStorage.removeItem(DRAFT_PREFIX + kind); } catch {}
    },
    getRecords() {
      try {
        const arr = JSON.parse(localStorage.getItem(REC_KEY) || '[]');
        return Array.isArray(arr) ? arr : [];
      } catch { return []; }
    },
    addRecord(rec) {
      if (!rec || !rec.shortUrl) return;
      const list = this.getRecords().filter(x => x.id !== rec.id && x.shortUrl !== rec.shortUrl);
      list.unshift({
        id: String(rec.id || ''),
        kind: rec.kind === 'album' ? 'album' : 'card',
        title: String(rec.title || '未命名作品').slice(0, 48),
        cover: String(rec.cover || ''),
        shortUrl: String(rec.shortUrl),
        createdAt: rec.createdAt || Date.now(),
      });
      try { localStorage.setItem(REC_KEY, JSON.stringify(list.slice(0, 40))); } catch {}
    },
    removeRecord(idOrUrl) {
      const list = this.getRecords().filter(x => x.id !== idOrUrl && x.shortUrl !== idOrUrl);
      try { localStorage.setItem(REC_KEY, JSON.stringify(list)); } catch {}
    },
    openDrawer(toastFn) {
      const toast = toastFn || (() => {});
      let mask = document.getElementById('skVaultMask');
      if (!mask) {
        mask = document.createElement('div');
        mask.id = 'skVaultMask';
        mask.className = 'sk-drawer-mask';
        mask.innerHTML = `
          <div class="sk-drawer" role="dialog" aria-label="我的制作记录">
            <div class="sk-drawer-head">
              <h3>📦 我的已发记录</h3>
              <button type="button" class="sk-drawer-close" id="skVaultClose">×</button>
            </div>
            <div class="sk-drawer-body">
              <div style="font-size:12.5px;color:#a89e93;line-height:1.6">
                你生成过的每一条 6 位短链都会自动保存在本机，点「打开看回音」即可查看对方是否拆封、送心或留下回复贴纸。
              </div>
              <div class="sk-rec-list" id="skRecList"></div>
            </div>
          </div>`;
        document.body.appendChild(mask);
        mask.querySelector('#skVaultClose').onclick = () => mask.classList.remove('on');
        mask.addEventListener('click', e => { if (e.target === mask) mask.classList.remove('on'); });
      }

      const listEl = mask.querySelector('#skRecList');
      const renderList = (statsMap) => {
        const recs = this.getRecords();
        if (!recs.length) {
          listEl.innerHTML = '<div class="sk-empty">还没有已生成的短链记录。<br>去互动贺卡或多图画册点击「生成极短短链」就会自动归档到这里。</div>';
          return;
        }
        listEl.innerHTML = recs.map(r => {
          const st = statsMap && r.id && statsMap[r.id];
          const statHtml = st
            ? `<span class="sk-rec-stat">👁 ${st.opens} · ♥ ${st.likes} · 💌 ${st.replyCount}</span>`
            : '';
          const coverSrc = r.cover && !r.cover.startsWith('data:') ? r.cover : 'assets/thumbs/721.webp';
          return `
            <div class="sk-rec">
              <img src="${escHtml(coverSrc)}" alt="">
              <div class="sk-rec-info">
                <div class="sk-rec-title">${escHtml(r.title)}</div>
                <div class="sk-rec-meta">
                  <span class="sk-rec-tag">${r.kind === 'album' ? '多图画册' : '单张贺卡'}</span>
                  <span>${escHtml(fmtTime(r.createdAt))}</span>
                  ${statHtml}
                </div>
                <div class="sk-rec-acts">
                  <a href="${escHtml(r.shortUrl)}" target="_blank" rel="noopener">打开看回音 ↗</a>
                  <button type="button" data-copy="${escHtml(r.shortUrl)}">复制短链</button>
                  <button type="button" data-rm="${escHtml(r.id || r.shortUrl)}">删除</button>
                </div>
              </div>
            </div>`;
        }).join('');
      };

      renderList(null);
      mask.classList.add('on');

      listEl.onclick = async e => {
        const cp = e.target.closest('[data-copy]');
        if (cp) {
          const u = cp.dataset.copy;
          try { await navigator.clipboard.writeText(u); toast('短链已复制：' + u); }
          catch { prompt('请复制短链：', u); }
          return;
        }
        const rm = e.target.closest('[data-rm]');
        if (rm) {
          this.removeRecord(rm.dataset.rm);
          renderList(null);
          toast('已从记录中移除');
        }
      };

      // 批量拉取最新拆封与回音数
      const ids = this.getRecords().map(r => r.id).filter(Boolean).slice(0, 20);
      if (ids.length && global.location.protocol.startsWith('http')) {
        fetch('/api/echo?ids=' + encodeURIComponent(ids.join(',')))
          .then(r => r.json())
          .then(j => { if (j && j.ok && j.stats) renderList(j.stats); })
          .catch(() => {});
      }
    },
  };

  /* ================= 5. PWA Service Worker 注册 ================= */
  function registerPWA() {
    if ('serviceWorker' in navigator && global.location.protocol === 'https:') {
      global.addEventListener('load', () => {
        navigator.serviceWorker.register('/sw.js').catch(() => {});
      }, { once: true });
    }
  }

  global.SuibiKit = {
    Audio: AudioEngine,
    Gate,
    Echo,
    Vault,
    registerPWA,
    normAnswer,
  };
})(window);
