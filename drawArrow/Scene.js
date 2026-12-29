/*
	O desenho da partida, em perspectiva inclinada.
	As regras continuam num plano visto de cima: x e y são o ponto do chão em que cada um pisa.
	Aqui a altura vira deslocamento para cima, e quem está mais embaixo na tela é desenhado por último.
	Tudo vai para uma imagem pequena, em que 1 pixel = 1 unidade do mundo, e só no fim ela é ampliada:
	assim os pixels de todos os desenhos ficam do mesmo tamanho e alinhados.
*/

// Cada personagem é uma tabela: uma linha por direção, uma coluna por quadro.
// ox, oy: onde fica o pé dentro do quadro. Gerado por arte/elenco.py
const SHEETS = {
	player: { w: 72, h: 72, ox: 36, oy: 50, dirs: 16 },
	player_pernas: { w: 48, h: 48, ox: 24, oy: 34, dirs: 16 },
	soldier: { w: 60, h: 60, ox: 30, oy: 42, dirs: 16 },
	archer: { w: 72, h: 68, ox: 36, oy: 46, dirs: 16 },
	lancer: { w: 112, h: 96, ox: 56, oy: 58, dirs: 16 },
	boss: { w: 80, h: 92, ox: 40, oy: 66, dirs: 16 },
	knight: { w: 148, h: 140, ox: 74, oy: 88, dirs: 16 },
	lance: { w: 176, h: 140, ox: 88, oy: 70, dirs: 32 },
	flecha: { w: 72, h: 60, ox: 36, oy: 30, dirs: 48 },
};
const SHADE = 'rgba(14,34,58,.36)';		// Cor de todas as sombras
const ARROW_HEIGHT = 15;				// A flecha voa na altura do peito e desce até o chão

const world = document.createElement('canvas');		// A imagem pequena
const worldCtx = world.getContext('2d', { alpha: false });
const big = document.createElement('canvas');		// Ampliação intermediária, em múltiplo inteiro
const bigCtx = big.getContext('2d', { alpha: false });
const stencil = document.createElement('canvas');	// Rascunho para pintar um personagem de uma cor só
const stencilCtx = stencil.getContext('2d');
stencil.width = stencil.height = 180;
let mood = null, clouds = null;						// Luz geral e sombra das nuvens

////////////////////////////////////////////////////////////////
// Personagens

function drawUnit(name, frame, x, y, angle, up = 0) {
	const s = SHEETS[name], turns = Math.round(angle / (Math.PI * 2) * s.dirs);
	const row = ((turns % s.dirs) + s.dirs) % s.dirs;
	ctx.drawImage(img[name], frame * s.w, row * s.h, s.w, s.h, Math.round(x) - s.ox, Math.round(y - up) - s.oy, s.w, s.h);
}

// O mesmo personagem, todo de uma cor: clarão de quem levou um golpe
function drawFlash(name, frame, x, y, angle, color, alpha) {
	const main = ctx, s = SHEETS[name];
	stencilCtx.globalCompositeOperation = 'source-over';
	stencilCtx.clearRect(0, 0, stencil.width, stencil.height);
	ctx = stencilCtx;
	drawUnit(name, frame, s.ox, s.oy, angle);
	ctx = main;
	stencilCtx.globalCompositeOperation = 'source-in';
	stencilCtx.fillStyle = color;
	stencilCtx.fillRect(0, 0, stencil.width, stencil.height);
	ctx.globalAlpha = alpha;
	ctx.drawImage(stencil, Math.round(x) - s.ox, Math.round(y) - s.oy);
	ctx.globalAlpha = 1;
}

function drawShadow(x, y, rx, ry = rx * 0.6) {
	ctx.fillStyle = SHADE;
	ctx.beginPath();
	ctx.ellipse(Math.round(x) + rx * 0.22, Math.round(y) + 1, rx, ry, 0, 0, Math.PI * 2);
	ctx.fill();
}

function drawBar(x, y, w, k, color) {
	x = Math.round(x - w / 2);
	y = Math.round(y);
	ctx.fillStyle = '#14162a';
	ctx.fillRect(x - 1, y - 1, w + 2, 5);
	ctx.fillStyle = color;
	ctx.fillRect(x, y, Math.round(w * k), 3);
}

////////////////////////////////////////////////////////////////
// Luzes: manchas somadas por cima de tudo

const glowImages = {};
let lights = [];

function light(x, y, r, color, alpha = 1) {
	lights.push([x, y, r, color, alpha]);
}

function glowImage(color) {
	if (glowImages[color]) return glowImages[color];
	const c = document.createElement('canvas');
	c.width = c.height = 64;
	const g = c.getContext('2d'), shine = g.createRadialGradient(32, 32, 0, 32, 32, 32);
	[[0, .9], [.25, .42], [.6, .11], [1, 0]].forEach(([at, a]) => shine.addColorStop(at, `rgba(${color},${a})`));
	g.fillStyle = shine;
	g.fillRect(0, 0, 64, 64);
	return glowImages[color] = c;
}

// Sol quente entrando por cima à esquerda, canto oposto frio, bordas escuras
function makeMood(w, h) {
	mood = document.createElement('canvas');
	mood.width = w;
	mood.height = h;
	const g = mood.getContext('2d');
	const sun = g.createLinearGradient(0, 0, w, h);
	sun.addColorStop(0, 'rgba(255,214,140,.34)');
	sun.addColorStop(.45, 'rgba(255,200,150,.05)');
	sun.addColorStop(1, 'rgba(40,50,130,.34)');
	g.fillStyle = sun;
	g.fillRect(0, 0, w, h);
	const edge = g.createRadialGradient(w / 2, h / 2, Math.min(w, h) * .45, w / 2, h / 2, Math.hypot(w, h) * .56);
	edge.addColorStop(0, 'rgba(12,16,52,0)');
	edge.addColorStop(1, 'rgba(12,16,52,.55)');
	g.fillStyle = edge;
	g.fillRect(0, 0, w, h);
}

// Sombras de nuvem: manchas suaves que se repetem sem emenda
function makeClouds() {
	const S = 256;
	clouds = document.createElement('canvas');
	clouds.width = clouds.height = S;
	const g = clouds.getContext('2d');
	const spots = [[40, 60, 62], [92, 84, 48], [10, 88, 40], [186, 30, 40], [214, 52, 34], [170, 190, 66], [120, 214, 44], [228, 206, 38]];
	for (const [x, y, r] of spots) {
		for (const dx of [-S, 0, S]) for (const dy of [-S, 0, S]) {
			const c = g.createRadialGradient(x + dx, y + dy, 0, x + dx, y + dy, r);
			c.addColorStop(0, 'rgba(10,26,66,.17)');
			c.addColorStop(.6, 'rgba(10,26,66,.10)');
			c.addColorStop(1, 'rgba(10,26,66,0)');
			g.fillStyle = c;
			g.fillRect(x + dx - r, y + dy - r, r * 2, r * 2);
		}
	}
}

////////////////////////////////////////////////////////////////
// Partículas: só enfeite, andam com os passos do jogo (param junto com ele)

let bits = [];

function bit(x, y, z, o) {
	if (bits.length < 400) bits.push({ x, y, z, vx: 0, vy: 0, vz: 0, g: 0.16, age: 0, life: 30, size: 2, color: '#fff', ...o });
}

function burst(x, y, z, n, colors, power = 1, o = {}) {
	for (let i = 0; i < n; i++) {
		const a = random(0, Math.PI * 2), v = random(0.4, 1.8) * power;
		bit(x, y, z, {
			vx: Math.cos(a) * v, vy: Math.sin(a) * v * 0.8, vz: random(0.8, 2.6) * power,
			life: Math.round(random(18, 38)), size: Math.random() < 0.4 ? 3 : 2, color: colors[i % colors.length], ...o,
		});
	}
}

function dust(x, y, n = 1) {
	for (let i = 0; i < n; i++) bit(x + random(-4, 4), y + random(-2, 2), 1, {
		vx: random(-.25, .25), vy: random(-.1, .1), vz: random(.15, .4), g: 0, life: Math.round(random(14, 26)), size: 3, color: map.theme.dust, fade: true,
	});
}

function updateBits() {
	for (const b of bits) {
		b.age++;
		b.x += b.vx;
		b.y += b.vy;
		b.z += b.vz;
		b.vz -= b.g;
		if (b.z < 0) { // Quica no chão
			b.z = 0;
			b.vz *= -0.4;
			b.vx *= 0.6;
			b.vy *= 0.6;
		}
	}
	removeIf(bits, b => b.age > b.life);
	// Poeira de quem está correndo
	for (const e of enemies) {
		if (e.state === 'charge' && ticks % 2 === 0) dust(e.x - Math.cos(e.angle) * 18, e.y - Math.sin(e.angle) * 18, 2);
		else if (e.state === 'thrust') dust(e.x, e.y);
	}
	if (player.moving && player.steps % 12 === 0) dust(player.x, player.y);
}

function showBit(b) {
	const left = 1 - b.age / b.life;
	ctx.globalAlpha = b.fade ? left * 0.5 : Math.min(left * 3, 1);
	ctx.fillStyle = b.color;
	const s = b.fade ? Math.round(b.size + (1 - left) * 3) : b.size;
	ctx.fillRect(Math.round(b.x - s / 2), Math.round(b.y - b.z - s / 2), s, s);
	ctx.globalAlpha = 1;
}

// Pólen ou pétalas flutuando pela tela. A posição sai direto do relógio do jogo, sem guardar nada
function showAir(x0, y0, w, h) {
	const { color, amount, glow } = map.theme.air;
	for (let i = 0; i < amount; i++) {
		const t = ticks + i * 977, m = 40;
		const wrap = (v, size) => ((v % size) + size) % size - m;
		const x = wrap(i * 137.5 + t * (0.16 + i % 5 * 0.05) + Math.sin(t / 70 + i) * 14 - x0, w + m * 2);
		const y = wrap(i * 91.7 + t * (0.07 + i % 3 * 0.04) + Math.sin(t / 53 + i * 2) * 9 - y0, h + m * 2);
		const a = 0.35 + 0.35 * Math.sin(t / 45 + i);
		if (a <= 0.02) continue;
		ctx.globalAlpha = a;
		ctx.fillStyle = color[i % color.length];
		ctx.fillRect(Math.round(x + x0), Math.round(y + y0), i % 3 ? 1 : 2, i % 4 ? 1 : 2);
		if (glow && i % 3 === 0) light(x + x0, y + y0, 7, glow, a * 0.5);
	}
	ctx.globalAlpha = 1;
}

////////////////////////////////////////////////////////////////
// Copas e colunas ficam transparentes quando alguém (ou uma flecha) está atrás delas

function updateCovers() {
	const hidden = [player, ...enemies, ...enemyArrows, ...drops];
	for (const o of map.objects) {
		if (!o.cover) continue;
		const { w, h } = o.cover, near = hidden.some(e => Math.abs(e.x - o.cx) < w && e.y < o.key && e.y > o.key - h);
		o.alpha += ((near ? 0.42 : 1) - o.alpha) * 0.14;
	}
}

////////////////////////////////////////////////////////////////

const middle = (o, k) => [lerp(o.px, o.x, k), lerp(o.py, o.y, k)];

function renderWorld(k) {
	const w = Math.ceil(view.w) + 2, h = Math.ceil(view.h) + 2;
	if (world.width !== w || world.height !== h) {
		world.width = w;
		world.height = h;
		makeMood(w, h);
	}
	if (!clouds) makeClouds();
	let cx = lerp(camera.px, camera.x, k), cy = lerp(camera.py, camera.y, k);
	if (shake > 0) {
		cx = clamp(cx - Math.sin(ticks * 2.1) * shake / 4, 0, Math.max(W - view.w, 0));
		cy = clamp(cy - Math.cos(ticks * 2.7) * shake / 4, 0, Math.max(H - view.h, 0));
	}
	const x0 = Math.floor(cx), y0 = Math.floor(cy);

	ctx = worldCtx;
	ctx.setTransform(1, 0, 0, 1, -x0, -y0);
	ctx.imageSmoothingEnabled = false;
	ctx.fillStyle = '#000';
	ctx.fillRect(x0, y0, w, h);
	lights = [];

	// 1. Chão, água e avisos
	ctx.drawImage(map.image, 0, 0);
	map.showFountain();
	for (const e of enemies) e.showWarning();

	// 2. Tudo que tem altura, de trás para a frente
	const list = [];
	for (const o of map.objects) if (o.x < x0 + w && o.x + o.w > x0 && o.y < y0 + h && o.y + o.h > y0) list.push([o.key, () => showObject(o)]);
	for (const d of drops) list.push([d.y, () => d.show()]);
	for (const a of landed) list.push([a.y + (a.onWall ? 12 : 0), () => {
		ctx.globalAlpha = Math.min(a.stuck / 20, 1);
		a.show(1);
		ctx.globalAlpha = 1;
	}]);
	for (const e of enemies) list.push([middle(e, k)[1], () => e.show(k)]);
	list.push([middle(player, k)[1], () => player.show(k)]);
	for (const a of [...arrows, ...enemyArrows]) list.push([middle(a, k)[1] + 10, () => a.show(k)]);
	for (const b of bits) list.push([b.y + 2, () => showBit(b)]);
	list.sort((a, b) => a[0] - b[0]);
	for (const [, show] of list) show();

	// 3. Ar, nuvens, luz
	showAir(x0, y0, w, h);
	showFront(k);
	ctx.imageSmoothingEnabled = true;
	const S = 768, dx = (ticks * 0.12) % S, dy = (ticks * 0.05) % S;
	for (let x = Math.floor((x0 - dx) / S) * S + dx; x < x0 + w; x += S) {
		for (let y = Math.floor((y0 - dy) / S) * S + dy; y < y0 + h; y += S) ctx.drawImage(clouds, x, y, S, S);
	}
	ctx.globalCompositeOperation = 'soft-light';
	ctx.drawImage(mood, x0, y0);
	ctx.globalCompositeOperation = 'lighter';
	for (const [x, y, r, color, alpha] of lights) {
		ctx.globalAlpha = alpha;
		ctx.drawImage(glowImage(color), x - r, y - r, r * 2, r * 2);
	}
	ctx.globalAlpha = 1;
	ctx.globalCompositeOperation = 'source-over';
	ctx = screen;
	return [cx - x0, cy - y0];
}

function showObject(o) {
	ctx.globalAlpha = o.alpha;
	const f = o.frames ? Math.floor(ticks / 6) % o.frames : 0;
	ctx.drawImage(o.image, (o.sx || 0) + f * o.w, 0, o.w, o.h, o.x, o.y, o.w, o.h);
	ctx.globalAlpha = 1;
}

// Por cima de todos: ondas e o que o laboratório quiser mostrar
function showFront() {
	for (const w of rings) {
		const t = w.age / 24;
		ctx.strokeStyle = `rgba(170,225,255,${1 - t})`;
		ctx.lineWidth = 4;
		ctx.beginPath();
		ctx.arc(w.x, w.y, 22 + w.age * 4, 0, Math.PI * 2);
		ctx.stroke();
		light(w.x, w.y - 10, 70 + 90 * t, '120,200,255', (1 - t) * 0.8);
	}
}

// Amplia a imagem pequena para a janela. Primeiro num múltiplo inteiro, sem borrar; depois ajusta o resto
function showWorld([dx, dy]) {
	const n = Math.ceil(scale);
	let from = world, m = 1;
	if (n <= 3 && n !== scale) {
		if (big.width !== world.width * n || big.height !== world.height * n) {
			big.width = world.width * n;
			big.height = world.height * n;
		}
		bigCtx.imageSmoothingEnabled = false;
		bigCtx.drawImage(world, 0, 0, big.width, big.height);
		from = big;
		m = n;
	}
	ctx.imageSmoothingEnabled = m > 1;
	ctx.drawImage(from, dx * m, dy * m, view.w * m, view.h * m, 0, 0, view.w, view.h);
	ctx.imageSmoothingEnabled = false;
}
