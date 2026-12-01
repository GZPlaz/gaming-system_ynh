'use strict';
// Krillion: seven prompts, 25 seconds each; rarer right answers dive deeper.
BG.add({
  id: 'krillion', name: 'Krillion', icon: '🦐', daily: true,
  desc: 'Seven prompts. The rarer your right answer, the deeper you dive.',
  how: 'Each day has seven prompts like "Name a fruit starting with P". You get 25 seconds to type one answer. Right answers score 10–100 points: the rarer your answer, the more points, and every point takes you deeper into the ocean. Running out of time scores nothing.',
  async play(el) {
    const p = await BG.daily('krillion', el); if (!p) return;
    const P = p.data.prompts, K = 'krillion:' + p.date, SECS = 25, MPP = 15;
    let cid = BG.store.get('kcid');
    if (!cid) { cid = Math.random().toString(36).slice(2) + Date.now().toString(36); BG.store.set('kcid', cid); }
    const st = BG.store.get(K, {res: [], started: null});
    const box = h('div', {class: 'kr'});
    el.append(box);
    const points = () => st.res.reduce((s, r) => s + (r.points || 0), 0);
    const depth = () => points() * MPP;
    const zone = m => (m < 200 ? ['Sunlight zone', '🐠'] : m < 1000 ? ['Twilight zone', '🦑'] : m < 4000 ? ['Midnight zone', '🐙'] : m < 6000 ? ['The abyss', '🦀'] : ['Hadal trench', '🦐']);
    const gauge = () => {
      const m = depth(), [z, icon] = zone(m);
      return h('div', {class: 'kr-gauge'}, h('div', {class: 'kr-sea'}, h('span', {class: 'kr-diver', style: `top:${Math.max(6, Math.min(94, (m / (P.length * 100 * MPP)) * 100))}%`}, icon)),
        h('div', {}, h('b', {}, `${m.toLocaleString()} m`), h('small', {}, z)));
    };
    const emojiFor = r => (!r.valid ? '⬛' : r.points >= 80 ? '🐙' : r.points >= 50 ? '🐟' : '🦐');
    const shareText = () => `Krillion #${p.number} 🌊 ${depth().toLocaleString()} m\n` + st.res.map(emojiFor).join('');
    const send = async (i, text) => {
      let r;
      try {
        r = await (await fetch('api/krillion/answer', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({i, answer: text, cid})})).json();
        if (r.error) throw 0;
      } catch { r = {valid: false, points: 0, popular: [], rare: []}; }
      st.res[i] = {text, ...r}; st.started = null;
      BG.store.set(K, st);
      if (st.res.length === P.length) {
        BG.done('krillion', p.date, {title: `${depth().toLocaleString()} m deep`, text: `${zone(depth())[0]} · ${points()} points`, share: shareText()});
      }
      draw();
    };
    const resultCard = (r, i) => h('div', {class: 'kr-result ' + (r.valid ? 'ok' : 'bad')}, h('small', {}, `${i + 1}. ${P[i].prompt}`),
      h('b', {}, r.valid ? `${r.answer} · +${r.points}` : r.text ? `“${r.text}” isn't on the list` : "Time's up!"),
      r.popular && r.popular.length ? h('span', {}, 'Popular: ' + r.popular.map(x => x.answer + (x.pct != null ? ` (${x.pct}%)` : '')).join(', ')) : null,
      r.rare && r.rare.length ? h('span', {}, 'Deep cuts: ' + r.rare.join(', ')) : null);
    const draw = () => {
      const i = st.res.length;
      if (i >= P.length) {
        return box.replaceChildren(gauge(), h('p', {class: 'msg'}, `You dove ${depth().toLocaleString()} m!`),
          h('div', {class: 'kr-results'}, st.res.map(resultCard)), h('button', {class: 'primary', onclick: () => BG.share(shareText())}, 'Share result'));
      }
      if (!st.started) {
        return box.replaceChildren(gauge(), i ? resultCard(st.res[i - 1], i - 1) : h('p', {class: 'muted'}, `${P.length} prompts · ${SECS} seconds each · rarer right answers dive deeper`),
          h('button', {class: 'primary', onclick: () => { st.started = Date.now(); BG.store.set(K, st); draw(); }}, i ? `Next prompt (${i + 1}/${P.length})` : '🌊 Start diving'));
      }
      const left = SECS - (Date.now() - st.started) / 1000;
      if (left <= 0) return send(i, '');
      let sent = false;
      const go = text => { if (!sent) { sent = true; send(i, text); } };
      const inp = h('input', {placeholder: 'Your answer', autocomplete: 'off', autocapitalize: 'words', 'aria-label': 'Your answer'});
      inp.addEventListener('keydown', e => { if (e.key === 'Enter' && inp.value.trim()) go(inp.value.trim()); });
      box.replaceChildren(h('p', {class: 'muted'}, `Prompt ${i + 1} of ${P.length} · ${P[i].count} right answers`), h('blockquote', {class: 'riddle'}, P[i].prompt),
        h('div', {class: 'kr-bar'}, h('i', {style: `animation-duration:${left}s`})),
        h('div', {class: 'join-row wide'}, inp, h('button', {class: 'primary', onclick: () => { if (inp.value.trim()) go(inp.value.trim()); }}, 'Dive')), gauge());
      inp.focus();
      BG.later(() => go(''), left * 1000); // out of time: no points
    };
    draw();
  },
});
