// -- Tuck, the mascot: an original squirrel who files things, drawn here in the theme's colours. A drawing is a pose (what
// his paws hold) and a look (his face). Poses: hello (waves), reading (a receipt, eyes following the lines), cheer (hops,
// confetti), rest (dozes on an acorn), oops (a worried look), folder (carries one in), coin (holds a gold coin),
// clipboard (ticks a list), chart (holds up a bar chart, its bars growing), magnifier (looks a receipt over through a
// glass), calculator (taps one), receipts (one unrolls, another flutters off), writing (jots on a notepad), thinking (a
// paw at his chin), head (the face alone, for buttons). Each pose has its own look (TUCK_LOOKS); a trick or a reaction
// can give him another: happy, down, joy, giggle, sleepy, worried, think, dizzy, grumpy, surprised. He goes where
// nothing else is: empty states, the loading panel, a finished to-do, and each screen's headline, beside it.
// -- Tuck's drawing (pure: tested on its own)
const TUCK_LOOKS = { cheer: "joy", rest: "sleepy", oops: "worried", thinking: "think", reading: "down", clipboard: "down",
  chart: "down", magnifier: "down", calculator: "down", receipts: "down", writing: "down" };
const tkSpiral = cx => `<path class="tk-stroke tk-spiral" d="M${Array.from({ length: 22 }, (_, i) => {
  const a = i / 21 * 3.6 * Math.PI, d = .4 + i / 21 * 4.4;
  return `${(cx + d * Math.cos(a)).toFixed(1)} ${(46 + d * Math.sin(a)).toFixed(1)}`;
}).join(" L")}"/>`;
const tkEyes = (lx, ly, rx, ry, w, tall, g, cls = "") => `<g class="tk-eyes${cls}"><ellipse class="tk-ink" cx="${lx}" cy="${ly}" rx="${w}" ry="${tall}"/>`
  + `<ellipse class="tk-ink" cx="${rx}" cy="${ry}" rx="${w}" ry="${tall}"/><circle class="tk-glint" cx="${lx + 1.4}" cy="${ly - 1.6}" r="${g}"/>`
  + `<circle class="tk-glint" cx="${rx + 1.4}" cy="${ry - 1.6}" r="${g}"/></g>`;
const TUCK_EYES = {
  happy: tkEyes(47, 46, 65, 46, 4, 5, 1.6),
  down: tkEyes(47, 47.5, 65, 47.5, 4, 4.4, 1.3, " tk-read"),
  think: tkEyes(45.4, 44.6, 63.4, 44.6, 3.8, 4.6, 1.4),
  surprised: tkEyes(47, 45.5, 65, 45.5, 5, 5.8, 2),
  grumpy: tkEyes(47, 47, 65, 47, 4, 3, 1.1),
  joy: '<path class="tk-stroke" d="M43 47 Q47 41.5 51 47"/><path class="tk-stroke" d="M61 47 Q65 41.5 69 47"/>',
  sleepy: '<path class="tk-stroke" d="M43 45.5 Q47 49.5 51 45.5"/><path class="tk-stroke" d="M61 45.5 Q65 49.5 69 45.5"/>',
  dizzy: tkSpiral(47) + tkSpiral(65),
};
TUCK_EYES.giggle = TUCK_EYES.joy;
TUCK_EYES.worried = TUCK_EYES.happy;
const TUCK_SMILE = '<rect class="tk-tooth" x="53.8" y="59.4" width="4.4" height="3.6" rx=".8"/><path class="tk-stroke" d="M50 58.6 Q53 61.6 56 58.6 Q59 61.6 62 58.6"/>';
const TUCK_GRIN = '<path class="tk-ink" d="M50 58.5 Q56 69 62 58.5 Z"/><rect class="tk-tooth" x="53.8" y="58.4" width="4.4" height="3.2" rx=".8"/>';
const TUCK_MOUTHS = { joy: TUCK_GRIN, giggle: TUCK_GRIN,
  worried: '<path class="tk-stroke" d="M50.5 62 Q53.25 59.5 56 62 Q58.75 64.5 61.5 62"/>',
  think: '<path class="tk-stroke" d="M52 61 Q56 59.8 60.5 61.6"/>',
  dizzy: '<path class="tk-stroke" d="M49.5 61 l3 -2.2 3 2.2 3 -2.2 3 2.2"/>',
  grumpy: '<path class="tk-stroke" d="M50.5 63.5 Q56 58 61.5 63.5"/>',
  surprised: '<ellipse class="tk-ink" cx="56" cy="61.6" rx="2.7" ry="3.4"/>' };
const TUCK_BROWS = { worried: "M42.5 41.5 L50 39.5 M62 39.5 L69.5 41.5", think: "M61.5 38.6 Q65.5 35.6 70 38.2",
  grumpy: "M42 38.8 L51.5 42.6 M70 38.8 L60.5 42.6", surprised: "M42.5 38 Q47 35.5 51.5 38 M60.5 38 Q65 35.5 69.5 38" };
// what floats by his face in a look: zzz, a bead of worry, thought dots, stars round his head, huffs
const TUCK_NEAR = {
  sleepy: '<text class="tk-z" x="84" y="26">z</text><text class="tk-z" x="92" y="16">z</text>',
  worried: '<path class="tk-drop" d="M84 40 q3.5 5 0 7.5 q-3.5 -2.5 0 -7.5 z"/>',
  think: '<g class="tk-dots"><circle class="tk-puff" cx="30" cy="31" r="2.2"/><circle class="tk-puff" cx="23" cy="22" r="3.2"/>'
    + '<circle class="tk-puff" cx="14" cy="10" r="4.6"/></g>',
  dizzy: '<g class="tk-orbit">' + [[56, 14], [33, 26], [79, 26]].map(([x, y]) => `<path class="tk-star" d="M${x} ${y - 5} l1.5 3.4 3.6 .4 -2.7 2.4 .8 3.6 -3.2 -1.9 -3.2 1.9 .8 -3.6 -2.7 -2.4 3.6 -.4 z"/>`).join("") + "</g>",
  grumpy: '<path class="tk-huff" d="M20 40 q-5 -1 -7 -5 M18 47 q-6 0 -9 -2 M92 40 q5 -1 7 -5 M94 47 q6 0 9 -2"/>',
};
const TUCK_HAT = '<g class="tk-hat"><path class="tk-hat-cone" d="M46.5 30 L57 5 L67.5 30 Q57 25.5 46.5 30Z"/>'
  + '<path class="tk-hat-stripe" d="M50.5 21 Q57 18.5 63.5 21 M53.5 13.5 Q57 12 60.5 13.5"/><circle class="tk-hat-pom" cx="57" cy="5" r="3.6"/></g>';
// pose: what his paws hold. look: his face, else the pose's own (TUCK_LOOKS). hat: a party hat. headOnly: the face alone,
// in the look (the chat's header and replies: reading while he thinks, cheer after).
function tuckSvg(mood = "hello", headOnly = false, look = "", hat = false) {
  const head = mood === "head" || headOnly, face = TUCK_EYES[look] ? look : TUCK_LOOKS[mood] || "happy";
  const cheeks = face === "giggle" ? '<ellipse class="tk-blush" cx="39" cy="56" rx="6" ry="3.8"/><ellipse class="tk-blush" cx="73" cy="56" rx="6" ry="3.8"/>' : "";
  const art = '<path class="tk-fur" d="M38 41 L35 19 L52 30 Z"/><path class="tk-pink" d="M40 36 L38.5 25 L48 31 Z"/>'
    + '<path class="tk-fur" d="M74 41 L77 19 L60 30 Z"/><path class="tk-pink" d="M72 36 L73.5 25 L64 31 Z"/>'
    + '<path class="tk-tuft" d="M35 20 q-3 -3 -2 -6 M35 20 q1 -3.5 3 -5 M77 20 q3 -3 2 -6 M77 20 q-1 -3.5 -3 -5"/>'
    + '<circle class="tk-fur" cx="56" cy="48" r="22"/>'
    + '<g transform="rotate(-38 80 31)"><rect class="tk-pencil" x="72" y="29" width="16" height="4.2" rx="1"/><path class="tk-pencil" d="M88 29 L93 31.1 L88 33.2 Z"/>'
    + '<path class="tk-lead" d="M91.4 30.4 L93 31.1 L91.4 31.8 Z"/><rect class="tk-eraser" x="69.6" y="29" width="3" height="4.2" rx="1"/></g>'
    + '<path class="tk-visor" d="M33.5 37.5 Q56 23 78.5 37.5 L81.5 42.5 Q56 30 30.5 42.5 Z"/><path class="tk-band" d="M35.5 36.5 Q56 23.5 76.5 36.5"/>'
    + '<ellipse class="tk-cream" cx="56" cy="57" rx="11.5" ry="8"/><circle class="tk-cheek" cx="40" cy="55" r="3.8"/><circle class="tk-cheek" cx="72" cy="55" r="3.8"/>'
    + cheeks + TUCK_EYES[face] + (TUCK_BROWS[face] ? `<path class="tk-stroke" d="${TUCK_BROWS[face]}"/>` : "")
    + '<ellipse class="tk-ink" cx="56" cy="52.6" rx="3.3" ry="2.4"/>' + (TUCK_MOUTHS[face] || TUCK_SMILE) + (hat ? TUCK_HAT : "");
  if (head) return `<svg viewBox="27 12 66 62" aria-hidden="true">${art}</svg>`;
  const paws = { hello: '<ellipse class="tk-fur" cx="43" cy="81" rx="5" ry="8" transform="rotate(25 43 81)"/>'
      + '<g class="tk-wave"><ellipse class="tk-fur" cx="81" cy="63" rx="5.2" ry="10.5" transform="rotate(38 81 63)"/></g>',
    reading: '<path class="tk-paper" d="M41 69 h30 v27 l-3.75 3 -3.75 -3 -3.75 3 -3.75 -3 -3.75 3 -3.75 -3 -3.75 3 -3.75 -3 Z"/>'
      + '<path class="tk-rule" d="M46 76 h20 M46 81.5 h13 M46 87 h17"/><path class="tk-tick" d="M47 92 l2.2 2.2 4.4 -4.6"/>'
      + '<circle class="tk-fur" cx="41.5" cy="84" r="5"/><circle class="tk-fur" cx="70.5" cy="84" r="5"/>',
    cheer: '<ellipse class="tk-fur" cx="31" cy="63" rx="5.2" ry="10.5" transform="rotate(-38 31 63)"/>'
      + '<ellipse class="tk-fur" cx="81" cy="63" rx="5.2" ry="10.5" transform="rotate(38 81 63)"/>',
    rest: '<ellipse class="tk-nut" cx="56" cy="89" rx="9" ry="10"/><path class="tk-cap" d="M45.5 85 Q56 72 66.5 85 Z"/><path class="tk-stroke" d="M56 75.5 v-3.5"/>'
      + '<circle class="tk-fur" cx="46" cy="88" r="5"/><circle class="tk-fur" cx="66" cy="88" r="5"/>',
    oops: '<ellipse class="tk-fur" cx="38" cy="66" rx="5" ry="7.5" transform="rotate(-20 38 66)"/>'
      + '<ellipse class="tk-fur" cx="74" cy="66" rx="5" ry="7.5" transform="rotate(20 74 66)"/>',
    folder: '<path class="tk-folder-back" d="M37 74 h12 l3 4 h22 v22 h-37 Z"/><rect class="tk-paper" x="42" y="71" width="26" height="14" rx="1"/>'
      + '<path class="tk-rule" d="M46 76 h18 M46 80.5 h11"/><path class="tk-folder" d="M35.5 81 h40 l-2.5 19 h-35 Z"/>'
      + '<circle class="tk-fur" cx="38" cy="91" r="5"/><circle class="tk-fur" cx="73" cy="91" r="5"/>',
    coin: '<circle class="tk-coin" cx="56" cy="85" r="13"/><circle class="tk-coin-rim" cx="56" cy="85" r="9.5"/>'
      + '<text class="tk-coin-s tk-coin-big" x="56" y="90.6" text-anchor="middle">$</text>'
      + '<circle class="tk-fur" cx="43" cy="88" r="5"/><circle class="tk-fur" cx="69" cy="88" r="5"/>',
    clipboard: '<rect class="tk-board" x="41" y="68" width="30" height="34" rx="3"/><rect class="tk-paper" x="44" y="72" width="24" height="27" rx="1"/>'
      + '<rect class="tk-clip" x="50" y="65.5" width="12" height="6" rx="2"/><path class="tk-tick" d="M47 79 l2 2 3.6 -3.8 M47 87 l2 2 3.6 -3.8"/>'
      + '<path class="tk-rule" d="M55 79.5 h10 M55 87.5 h10 M47 94.5 h17"/>'
      + '<circle class="tk-fur" cx="41.5" cy="87" r="5"/><circle class="tk-fur" cx="70.5" cy="87" r="5"/>',
    chart: '<rect class="tk-board" x="38" y="68" width="36" height="32" rx="3"/><rect class="tk-paper" x="41" y="71" width="30" height="26" rx="1"/>'
      + '<rect class="tk-bar tk-bar1" x="45" y="85" width="5" height="9" rx="1"/><rect class="tk-bar tk-bar2" x="53.5" y="80" width="5" height="14" rx="1"/>'
      + '<rect class="tk-bar tk-bar3" x="62" y="75" width="5" height="19" rx="1"/><path class="tk-trend" d="M45 82 L52 77 L58 78.5 L67 71.5"/>'
      + '<circle class="tk-fur" cx="39" cy="88" r="5"/><circle class="tk-fur" cx="73" cy="88" r="5"/>',
    magnifier: '<path class="tk-paper" d="M37 72 h26 v25 l-3.25 2.6 -3.25 -2.6 -3.25 2.6 -3.25 -2.6 -3.25 2.6 -3.25 -2.6 -3.25 2.6 -3.25 -2.6 Z"/>'
      + '<path class="tk-rule" d="M41 78 h17 M41 83.5 h11 M41 89 h15"/><circle class="tk-fur" cx="38" cy="88" r="5"/>'
      + '<g class="tk-lens"><path class="tk-handle" d="M64.5 86.5 L74 97"/><circle class="tk-glass" cx="58" cy="80" r="8.6"/>'
      + '<path class="tk-gleam" d="M53 76.5 Q54.5 73.5 57.5 73"/><circle class="tk-fur" cx="74.5" cy="97" r="5"/></g>',
    calculator: '<rect class="tk-calc" x="41" y="67" width="30" height="35" rx="4"/><rect class="tk-screen" x="44.5" y="70.5" width="23" height="8" rx="1.5"/>'
      + '<path class="tk-digits" d="M47.5 74.5 h3 M52.5 74.5 h3 M57.5 74.5 h3"/><rect class="tk-cursor" x="62.5" y="72" width="2.6" height="5" rx=".5"/>'
      + [0, 1, 2].flatMap(r => [0, 1, 2].map(c => `<rect class="tk-key${r === 2 && c === 2 ? " tk-key-eq" : ""}" x="${45.5 + c * 7.5}" y="${82 + r * 6.3}" width="5.5" height="4.3" rx="1"/>`)).join("")
      + '<circle class="tk-fur" cx="41" cy="91" r="5"/><g class="tk-tap"><circle class="tk-fur" cx="70" cy="86" r="5"/></g>',
    receipts: '<g class="tk-slip"><path class="tk-paper" d="M84 70 h12 v14 l-2 -1.6 -2 1.6 -2 -1.6 -2 1.6 -2 -1.6 -2 1.6 Z"/><path class="tk-rule" d="M86.5 74.5 h7 M86.5 78.5 h4.5"/></g>'
      + '<g class="tk-unroll"><path class="tk-paper" d="M44 70 h24 v36 l-3 2.4 -3 -2.4 -3 2.4 -3 -2.4 -3 2.4 -3 -2.4 -3 2.4 -3 -2.4 Z"/>'
      + '<path class="tk-rule" d="M48 77 h16 M48 82.5 h10 M48 88 h13 M48 93.5 h9 M48 99 h14"/></g>'
      + '<rect class="tk-roll" x="42" y="66.5" width="28" height="5.5" rx="2.75"/><circle class="tk-fur" cx="42" cy="71" r="5"/><circle class="tk-fur" cx="70" cy="71" r="5"/>',
    writing: '<rect class="tk-paper" x="38" y="73" width="28" height="27" rx="1.5"/><path class="tk-spiral-top" d="M42 73 v-3 M47 73 v-3 M52 73 v-3 M57 73 v-3 M62 73 v-3"/>'
      + '<path class="tk-rule" d="M42 80 h20 M42 86 h20"/><path class="tk-jot" d="M42 92.5 q2 -3 4 0 t4 0 t4 0 t4 0"/><circle class="tk-fur" cx="38.5" cy="90" r="5"/>'
      + '<g class="tk-write"><g transform="translate(2 -7) rotate(-53 63 90)"><rect class="tk-pencil" x="55" y="88" width="15" height="4" rx="1"/>'
      + '<path class="tk-pencil" d="M55 88 L50.5 90 L55 92 Z"/><path class="tk-lead" d="M52 89.4 L50.5 90 L52 90.6 Z"/></g><circle class="tk-fur" cx="65" cy="84" r="5"/></g>',
    thinking: '<ellipse class="tk-fur" cx="52" cy="91" rx="9" ry="5" transform="rotate(-8 52 91)"/>'
      + '<g class="tk-chin"><ellipse class="tk-fur" cx="66" cy="75" rx="4.6" ry="9.5" transform="rotate(-22 66 75)"/><circle class="tk-fur" cx="63" cy="67" r="4.4"/></g>' };
  const extra = (mood === "cheer" ? '<g class="tk-conf"><rect class="c1" x="14" y="28" width="7" height="3.4" rx="1" transform="rotate(-24 17 30)"/>'
      + '<circle class="c2" cx="98" cy="22" r="2.8"/><rect class="c3" x="100" y="76" width="7" height="3.4" rx="1" transform="rotate(30 103 78)"/>'
      + '<circle class="c4" cx="16" cy="76" r="2.6"/><path class="c3" d="M24 12 l1.8 3.8 4 .8 -4 .8 -1.8 3.8 -1.8 -3.8 -4 -.8 4 -.8 z"/>'
      + '<circle class="tk-coin" cx="108" cy="46" r="7"/><text class="tk-coin-s" x="104.8" y="50">$</text></g>' : "") + (TUCK_NEAR[face] || "");
  const tail = "M70 99 C97 99 111 78 105 56 C100 37 82 29 76 42 C72 51 83 55 87 47";
  return '<svg viewBox="0 0 120 120" aria-hidden="true"><ellipse cx="56" cy="113" rx="34" ry="4.5" fill="currentColor" opacity=".1"/>'
    + `<g class="${mood === "cheer" ? "tk-hop" : "tk-me"}"><g class="tk-tail"><path class="tk-tail-o" d="${tail}"/><path class="tk-tail-f" d="${tail}"/><path class="tk-tail-s" d="${tail}"/></g>`
    + '<ellipse class="tk-dark" cx="44" cy="108" rx="9" ry="4.6"/><ellipse class="tk-dark" cx="68" cy="108" rx="9" ry="4.6"/>'
    + '<ellipse class="tk-fur" cx="56" cy="84" rx="24" ry="25"/><ellipse class="tk-cream" cx="56" cy="89" rx="15" ry="17"/>'
    + art + (paws[mood] || paws.hello) + `</g>${extra}</svg>`;
}
// -- end of Tuck's drawing
