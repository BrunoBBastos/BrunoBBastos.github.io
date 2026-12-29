/*
	Como jogar: cenas curtas que se repetem, jogadas de verdade por um "fantasma" no lugar do mouse e do teclado.
	Cada lição é uma função geradora: a cada yield passa um passo do jogo.
*/
const ghost = {
	keys: new Set(), mouse: null, aim: null, caption: '',
	taps: {},				// Tecla de skill apertada agora: { Q: passos que faltam }
	from: null,				// Onde a puxada começou
	direction() {
		return input.direction.call({ keys: this.keys });
	},
	reset() {
		this.keys.clear();
		this.mouse = this.aim = this.from = null;
		this.taps = {};
		this.keyboard = false;	// Mostra o W A S D?
		this.hud = false;		// Mostra as skills guardadas?
		this.slots = [];		// Teclas de skill que aparecem na cena
	},
};
let lesson = 0, script = null;

// Montagem da cena. As posições são medidas a partir do centro da tela
const at = (x, y) => [W / 2 + x * Math.min(view.w / 577, 1), H / 2 + y];

function* wait(n) {
	for (let i = 0; i < n; i++) yield;
}

function* walk(keys, n) {
	for (const k of keys) ghost.keys.add('Key' + k);
	for (let i = 0; i < n; i++) {
		if (!ghost.mouse && player.moving) player.angle = turn(player.angle, player.heading, 0.2);
		yield;
	}
	ghost.keys.clear();
}

// Leva o ponteiro até (x, y), medido do centro, em n passos
function* glide(x, y, n) {
	const [wx, wy] = at(x, y), to = { x: wx - camera.x, y: wy - camera.y }, from = ghost.mouse || { x: to.x + 40, y: to.y + 60 };
	for (let i = 1; i <= n; i++) {
		const t = i / n, ease = t * t * (3 - 2 * t);
		ghost.mouse = { x: lerp(from.x, to.x, ease), y: lerp(from.y, to.y, ease) };
		if (ghost.aim) ghost.aim.now = ghost.mouse;
		yield;
	}
}

// O gesto inteiro: aperta, puxa em pull passos, segura hold passos e solta
function* shot(x0, y0, x1, y1, pull, hold) {
	if (isTouch) { // No toque, a metade direita da tela é que puxa a flecha
		x0 += 230;
		x1 += 230;
	}
	yield* glide(x0, y0, 30);
	yield* wait(12);
	ghost.aim = new Aim('ghost', ghost.mouse);
	ghost.from = ghost.mouse;
	yield* glide(x1, y1, pull);
	yield* wait(hold);
	player.shoot(ghost.aim.angle(), ghost.aim.power());
	ghost.aim = ghost.from = null;
}

function* tap(skill) {
	ghost.taps[skill.id] = 16;
	player.use(skill);
	yield* wait(24);
}

function dummy(x, y, Type = Enemy) { // Inimigo parado, de alvo
	const e = new Type(...at(x, y));
	e.angle = Math.PI;
	e.behavior = () => { };
	enemies.push(e);
	return e;
}

const place = (x, y) => [player.x, player.y] = [player.px, player.py] = at(x, y);
const drop = (id, x, y) => drops.push(new SkillDrop(...at(x, y), SKILLS.find(s => s.id === id)));
const skill = id => SKILLS.find(s => s.id === id);
const EMPTY = Array(ROWS).fill('.'.repeat(COLS));
// Uma cerca de seis blocos à esquerda do centro
const FENCE = EMPTY.map((row, r) => r > 12 && r < 21 ? row.slice(0, 22) + '#' + row.slice(23) : row);

const LESSONS = [
	{
		*play() {
			ghost.caption = 'Andar';
			ghost.keyboard = true;
			place(-70, -40);
			yield* wait(30);
			yield* walk('D', 46);
			yield* walk('S', 24);
			yield* walk('A', 46);
			yield* walk('W', 24);
			yield* walk('SD', 34);
		},
	},
	{
		*play() {
			// Lento e longo: segura até encher e acerta de longe
			ghost.caption = 'Devagar: longe';
			place(-230, -10);
			dummy(236, -10);
			yield* shot(-110, 48, -225, 48, 75, 20);
			yield* wait(85);
			// Rápido e curto: só um toque, para quem está perto
			ghost.caption = 'Rápido: perto';
			dummy(-40, -10);
			yield* wait(20);
			yield* shot(-110, 48, -145, 48, 7, 2);
			yield* wait(40);
			dummy(-40, -10);
			yield* wait(12);
			yield* shot(-110, 48, -145, 48, 7, 2);
			yield* wait(70);
		},
	},
	{
		*play() {
			ghost.caption = skill('pierce').name;
			ghost.keyboard = ghost.hud = true;
			ghost.slots = ['pierce'];
			place(-210, -10);
			drop('pierce', -110, -10);
			for (const x of [40, 90, 140, 190]) dummy(x, -10);
			yield* wait(30);
			yield* walk('D', 42);
			yield* wait(25);
			yield* tap(skill('pierce'));
			yield* wait(15);
			yield* shot(-20, 48, -120, 48, 45, 20);
			yield* wait(100);
		},
	},
	{
		*play() {
			ghost.caption = skill('multi').name;
			ghost.keyboard = ghost.hud = true;
			ghost.slots = ['multi'];
			place(-210, -10);
			drop('multi', -110, -10);
			for (let i = -3; i <= 3; i++) dummy(-84 + Math.cos(i * 0.14) * 210, -10 + Math.sin(i * 0.14) * 210);
			yield* wait(30);
			yield* walk('D', 42);
			yield* wait(25);
			yield* tap(skill('multi'));
			yield* wait(15);
			yield* shot(-20, 48, -120, 48, 45, 20);
			yield* wait(90);
		},
	},
	{
		*play() {
			ghost.caption = 'Escudo: sozinho';
			ghost.keyboard = ghost.hud = true;
			place(-180, -10);
			drop('shield', -80, -10);
			yield* wait(30);
			yield* walk('D', 40);
			const e = new Enemy(...at(70, -10));
			e.angle = Math.PI;
			enemies.push(e);
			for (let i = 0; i < 240 && player.skills.shield; i++) yield;
			yield* wait(20);
			yield* shot(0, 48, -40, 48, 8, 4);
			yield* wait(70);
		},
	},
	{
		map: FENCE,
		*play() {
			ghost.caption = 'Salto';
			ghost.keyboard = ghost.hud = true;
			ghost.slots = ['jump'];
			place(-215, -10);
			drop('jump', -170, -10);
			drop('jump', 35, -10);
			yield* wait(30);
			// Por cima da cerca
			ghost.keys.add('KeyD');
			while (player.x < W / 2 - 105) yield;
			yield* tap(skill('jump'));
			while (player.x < W / 2 + 40) yield;
			ghost.keys.clear();
			// Por cima de um golpe
			const l = new Lancer(player.x + 105, player.y);
			l.angle = Math.PI;
			l.setState('windup', 1);
			enemies.push(l);
			yield* wait(52);
			ghost.keys.add('KeyD');
			yield* tap(skill('jump'));
			ghost.keys.clear();
			yield* wait(70);
		},
	},
];

function startTutorial(n) {
	if (n < 0) return;
	if (n >= LESSONS.length) return play(level);
	lesson = n;
	if (mode !== 'tutorial') setMode('tutorial');
	replay();
}

function replay() {
	const l = LESSONS[lesson];
	resetGame(l.stage ||= new GameMap({ map: l.map || EMPTY }, THEMES.campo));
	ghost.reset();
	script = l.play();
}

function updateTutorial() {
	for (const id of Object.keys(ghost.taps)) if (--ghost.taps[id] <= 0) delete ghost.taps[id];
	if (script.next().done) replay();
}

////////////////////////////////////////////////////////////////
// O que o fantasma está apertando (coordenadas da tela)

function keycap(x, y, w, down, paint) {
	const lip = down ? 0 : 5;
	y += 5 - lip;
	ctx.fillStyle = '#2b2142';
	ctx.fillRect(x - 2, y - 2, w + 4, 30 + lip);
	ctx.fillStyle = '#a8938a';
	ctx.fillRect(x, y + 26, w, lip);
	ctx.fillStyle = down ? '#ffd65a' : '#fbf1d6';
	ctx.fillRect(x, y, w, 26);
	paint(x + w / 2, y + 13);
}

// O que vai escrito na tecla. A de espaço leva o desenho da barra
const letter = text => (x, y) => {
	if (text === 'Espaço') {
		ctx.fillStyle = '#2b2142';
		ctx.fillRect(x - 18, y + 3, 36, 3);
		ctx.fillRect(x - 18, y - 4, 3, 7);
		ctx.fillRect(x + 15, y - 4, 3, 7);
		return;
	}
	ctx.font = '16px manaspc';
	ctx.textAlign = 'center';
	ctx.textBaseline = 'middle';
	ctx.fillStyle = '#2b2142';
	ctx.fillText(text, x, y);
};

function showGhost() {
	const y = view.h / 2 + 62, w = 28, gap = 34, { keys, taps, slots, aim, mouse, from } = ghost;
	let x = view.w / 2 - Math.min(260, view.w / 2 - 14);
	write(ghost.caption, 14, view.w < 560 ? 66 : 27, 20, { color: YELLOW, align: 'left' });
	if (ghost.keyboard && isTouch) { // Direcional do toque
		const d = ghost.direction(), n = Math.hypot(d.x, d.y) || 1;
		for (const [cx, cy, r, color] of [[x + 40, y + 28, 30, 'rgba(255,255,255,.3)'], [x + 40 + d.x / n * 16, y + 28 + d.y / n * 16, 13, '#fbf1d6']]) disc(cx, cy, r, r, color);
	}
	else if (ghost.keyboard) {
		keycap(x + gap, y, w, keys.has('KeyW'), letter('W'));
		'ASD'.split('').forEach((k, i) => keycap(x + gap * i, y + 35, w, keys.has('Key' + k), letter(k)));
	}
	slots.forEach((id, i) => {
		const s = skill(id), wide = s.key.length > 1 && !isTouch ? 88 : w, kx = view.w / 2 + 100 - wide / 2 + i * 60;
		if (isTouch) keycap(kx, y + 35, wide, taps[id], (cx, cy) => {
			ctx.fillStyle = '#33406e';	// Fundo escuro, para a asa clara aparecer
			ctx.fillRect(cx - 12, cy - 11, 24, 22);
			drawSprite(img.icons, SKILLS.indexOf(s), cx, cy);
		});
		else {
			drawSprite(img.icons, SKILLS.indexOf(s), kx + wide / 2, y + 16);
			keycap(kx, y + 35, wide, taps[id], letter(s.key));
		}
	});
	if (!mouse) return;
	if (from) { // Elástico do ponto em que apertou até o ponteiro
		const n = Math.max(Math.floor(Math.hypot(mouse.x - from.x, mouse.y - from.y) / 8), 1);
		for (let i = 0; i < n; i++) disc(lerp(from.x, mouse.x, i / n), lerp(from.y, mouse.y, i / n), 2, 2, '#fbf1d6');
		disc(from.x, from.y, 7, 7, '#fbf1d6');
		disc(from.x, from.y, 4, 4, '#e84a3c');
	}
	if (isTouch) { // Dedo
		const r = aim ? 13 : 17;
		disc(mouse.x, mouse.y, r + 2, r + 2, '#2b2142');
		disc(mouse.x, mouse.y, r, r, aim ? '#ffd65a' : '#fbf1d6');
		return;
	}
	if (aim) disc(mouse.x, mouse.y, 12, 12, 'rgba(255,214,90,.55)');
	const p = [[0, 0], [0, 20], [5, 15], [9, 23], [13, 21], [9, 13], [16, 13]].map(([a, b]) => [mouse.x + a, mouse.y + b]);
	for (const [a, b] of [[-2, 0], [2, 0], [0, -2], [0, 2]]) polygon(p.map(q => [q[0] + a, q[1] + b]), '#2b2142');
	polygon(p, aim ? '#ffd65a' : '#ffffff');
}
