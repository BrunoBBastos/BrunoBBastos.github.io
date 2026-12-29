/*
	O desenho da partida, em perspectiva inclinada, cor chapada e baixa resolução.
	As regras continuam num plano visto de cima: x e y são o ponto do chão em que cada um pisa.
	Aqui a altura vira deslocamento para cima, e quem está mais embaixo na tela é desenhado por último.
	Tudo vai para uma imagem pequena, em que 1 pixel = PX unidades do mundo, e só no fim ela é ampliada.
	Nada nela usa borda suavizada: as formas daqui (elipse, linha, polígono) são preenchidas pixel a pixel.
*/
const PX = 2;							// Quantas unidades do mundo cabem num pixel do desenho
const px = v => Math.round(v / PX) * PX;	// Encosta no pixel mais próximo

// Cada personagem é uma tabela: uma linha por direção, uma coluna por quadro. Medidas em pixels do desenho.
// ox, oy: onde fica o pé dentro do quadro. Gerado por arte/elenco.py
const SHEETS = {
	player: { w: 40, h: 36, ox: 20, oy: 25 },
	player_pernas: { w: 24, h: 24, ox: 12, oy: 16 },
	soldier: { w: 34, h: 34, ox: 17, oy: 24 },
	archer: { w: 40, h: 36, ox: 20, oy: 25 },
	lancer: { w: 60, h: 50, ox: 30, oy: 31 },
	boss: { w: 44, h: 52, ox: 22, oy: 38 },
	knight: { w: 80, h: 76, ox: 40, oy: 48 },
};
const DIRS = 16;
const SHADE = 'rgba(26,42,62,.4)';		// Cor de todas as sombras
const ARROW_HEIGHT = 17;				// A flecha voa na altura do peito e desce até o chão

const world = document.createElement('canvas');		// A imagem pequena
const worldCtx = world.getContext('2d', { alpha: false });
const big = document.createElement('canvas');		// Ampliação intermediária, em múltiplo inteiro
const bigCtx = big.getContext('2d', { alpha: false });
const stencil = document.createElement('canvas');	// Rascunho para pintar um personagem de uma cor só
const stencilCtx = stencil.getContext('2d');
stencil.width = stencil.height = 84;
let edges = null, clouds = null;					// Bordas escuras da tela e sombra das nuvens

////////////////////////////////////////////////////////////////
// Formas em pixel chapado (coordenadas do mundo)

function disc(x, y, rx, ry, color) {
	ctx.fillStyle = color;
	const y0 = px(y - ry);
	for (let yy = y0; yy < y + ry; yy += PX) {
		const t = (yy + PX / 2 - y) / ry;
		if (Math.abs(t) >= 1) continue;
		const half = rx * Math.sqrt(1 - t * t), x0 = px(x - half);
		ctx.fillRect(x0, yy, px(x + half) - x0, PX);
	}
}

function pixelLine(x0, y0, x1, y1, color, size = 1) {
	ctx.fillStyle = color;
	const n = Math.max(Math.round(Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0)) / PX), 1), back = (size >> 1) * PX;
	for (let i = 0; i <= n; i++) ctx.fillRect(px(x0 + (x1 - x0) * i / n) - back, px(y0 + (y1 - y0) * i / n) - back, size * PX, size * PX);
}

// Contorno de elipse, de um ângulo a outro
function arcLine(x, y, rx, ry, color, size = 1, from = 0, to = Math.PI * 2) {
	ctx.fillStyle = color;
	const n = Math.ceil(Math.max(rx, ry) * Math.abs(to - from) / PX * 1.1);
	let lx, ly;
	for (let i = 0; i <= n; i++) {
		const a = from + (to - from) * i / n, xx = px(x + Math.cos(a) * rx), yy = px(y + Math.sin(a) * ry);
		if (xx !== lx || yy !== ly) ctx.fillRect(xx, yy, size * PX, size * PX);
		lx = xx;
		ly = yy;
	}
}

function polygon(points, color) {
	ctx.fillStyle = color;
	const ys = points.map(p => p[1]), bottom = Math.max(...ys);
	for (let y = px(Math.min(...ys)); y < bottom; y += PX) {
		const cy = y + PX / 2, xs = [];
		points.forEach(([ax, ay], i) => {
			const [bx, by] = points[(i + 1) % points.length];
			if (ay <= cy !== by <= cy) xs.push(ax + (bx - ax) * (cy - ay) / (by - ay));
		});
		xs.sort((a, b) => a - b);
		for (let i = 0; i + 1 < xs.length; i += 2) ctx.fillRect(px(xs[i]), y, px(xs[i + 1]) - px(xs[i]), PX);
	}
}

// Pontos de um leque; inner > 0 deixa o miolo vazio
function fanPoints(x, y, angle, arc, reach, inner = 0) {
	const out = [], n = 16;
	for (let i = 0; i <= n; i++) out.push([x + Math.cos(angle - arc / 2 + arc * i / n) * reach, y + Math.sin(angle - arc / 2 + arc * i / n) * reach]);
	if (!inner) out.push([x, y]);
	else for (let i = n; i >= 0; i--) out.push([x + Math.cos(angle - arc / 2 + arc * i / n) * inner, y + Math.sin(angle - arc / 2 + arc * i / n) * inner]);
	return out;
}

// Avisos vermelhos no chão: por onde o golpe vai passar
function drawWarning(points) {
	const on = ticks % 10 < 5;
	polygon(points, `rgba(232,62,40,${on ? 0.55 : 0.36})`);
	points.forEach(([x, y], i) => pixelLine(x, y, ...points[(i + 1) % points.length], on ? '#ffc9a0' : '#ff9a72'));
}

function drawLane(x, y, angle, from, to, half) {
	const c = Math.cos(angle), s = Math.sin(angle);
	drawWarning([[from, -half], [to, -half], [to, half], [from, half]].map(([u, v]) => [x + c * u - s * v, y + s * u + c * v]));
}

function drawFan(x, y, angle, reach, arc) {
	drawWarning(fanPoints(x, y, angle, arc, reach));
}

////////////////////////////////////////////////////////////////
// Personagens

function drawUnit(name, frame, x, y, angle, up = 0) {
	const s = SHEETS[name], turns = Math.round(angle / (Math.PI * 2) * DIRS);
	const row = ((turns % DIRS) + DIRS) % DIRS;
	ctx.drawImage(img[name], frame * s.w, row * s.h, s.w, s.h, px(x) - s.ox * PX, px(y - up) - s.oy * PX, s.w * PX, s.h * PX);
}

// O mesmo personagem, todo de uma cor: clarão de quem levou um golpe
function drawFlash(name, frame, x, y, angle, color) {
	const main = ctx, s = SHEETS[name];
	stencilCtx.setTransform(1 / PX, 0, 0, 1 / PX, 0, 0);
	stencilCtx.imageSmoothingEnabled = false;
	stencilCtx.globalCompositeOperation = 'source-over';
	stencilCtx.clearRect(0, 0, stencil.width * PX, stencil.height * PX);
	ctx = stencilCtx;
	drawUnit(name, frame, s.ox * PX, s.oy * PX, angle);
	ctx = main;
	stencilCtx.globalCompositeOperation = 'source-in';
	stencilCtx.fillStyle = color;
	stencilCtx.fillRect(0, 0, stencil.width * PX, stencil.height * PX);
	ctx.drawImage(stencil, px(x) - s.ox * PX, px(y) - s.oy * PX, stencil.width * PX, stencil.height * PX);
}

const drawShadow = (x, y, rx, ry = rx * 0.5) => disc(x + 3, y, rx, ry, SHADE);

function drawBar(x, y, w, k, color) {
	x = px(x - w / 2);
	y = px(y);
	ctx.fillStyle = '#2b2142';
	ctx.fillRect(x - PX, y - PX, w + PX * 2, PX * 4);
	ctx.fillStyle = color;
	ctx.fillRect(x, y, px(w * k), PX * 2);
}

function pixelStar(x, y) {
	x = px(x);
	y = px(y);
	ctx.fillStyle = '#ffd65a';
	ctx.fillRect(x - PX, y, PX * 3, PX);
	ctx.fillRect(x, y - PX, PX, PX * 3);
	ctx.fillStyle = '#fff6cf';
	ctx.fillRect(x, y, PX, PX);
}

////////////////////////////////////////////////////////////////
// Luzes: três degraus chapados, somados por cima de tudo

let lights = [];

function light(x, y, r, color, alpha = 1) {
	lights.push([x, y, r, color, alpha]);
}

function showLights() {
	ctx.globalCompositeOperation = 'lighter';
	for (const [x, y, r, color, alpha] of lights) {
		for (const [k, a] of [[1, .09], [.68, .12], [.38, .2]]) disc(x, y, r * k, r * k, `rgba(${color},${a * alpha})`);
	}
	ctx.globalCompositeOperation = 'source-over';
}

// Cantos da tela mais escuros, dissolvidos em pontinhos
const BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5];
function makeEdges(w, h) {
	edges = document.createElement('canvas');
	edges.width = w;
	edges.height = h;
	const g = edges.getContext('2d');
	g.fillStyle = 'rgba(28,38,58,.34)';
	for (let y = 0; y < h; y++) {
		for (let x = 0; x < w; x++) {
			const d = Math.hypot((x / w - 0.5) * 1.05, y / h - 0.5) - 0.5;
			if (d * 4.5 > (BAYER[y % 4 * 4 + x % 4] + 0.5) / 16) g.fillRect(x, y, 1, 1);
		}
	}
}

// Sombras de nuvem: manchas chapadas, em dois tons, que se repetem sem emenda
const CLOUD = 420;
function makeClouds() {
	clouds = document.createElement('canvas');
	clouds.width = clouds.height = CLOUD;
	const main = ctx, g = clouds.getContext('2d');
	const spots = [[70, 90, 62, 34], [128, 108, 66, 30], [96, 128, 70, 26], [300, 250, 74, 36], [356, 274, 56, 28], [262, 280, 58, 24], [250, 60, 40, 18], [282, 70, 44, 16], [90, 330, 46, 20], [130, 344, 50, 18]];
	ctx = g;
	ctx.setTransform(1 / PX, 0, 0, 1 / PX, 0, 0);
	for (const grow of [1, 0.74]) {
		const layer = document.createElement('canvas');
		layer.width = layer.height = CLOUD;
		ctx = layer.getContext('2d');
		ctx.setTransform(1 / PX, 0, 0, 1 / PX, 0, 0);
		for (const [x, y, rx, ry] of spots) {
			for (const dx of [-CLOUD, 0, CLOUD]) for (const dy of [-CLOUD, 0, CLOUD]) disc((x + dx) * PX, (y + dy) * PX, rx * grow * PX, ry * grow * PX, '#1c2c4c');
		}
		g.setTransform(1, 0, 0, 1, 0, 0);
		g.globalAlpha = 0.08;
		g.drawImage(layer, 0, 0);
	}
	ctx = main;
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
	ctx.fillStyle = b.color;
	const size = b.fade ? (left > 0.6 ? 2 : 1) : b.size > 2 && left > 0.4 ? 2 : 1;	// Encolhe em vez de sumir aos poucos
	ctx.fillRect(px(b.x) - (size >> 1) * PX, px(b.y - b.z) - (size >> 1) * PX, size * PX, size * PX);
}

// Pólen ou pétalas flutuando pela tela. A posição sai direto do relógio do jogo, sem guardar nada
function showAir(x0, y0, w, h) {
	const { color, amount, glow } = map.theme.air;
	for (let i = 0; i < amount; i++) {
		const t = ticks + i * 977, m = 40;
		const wrap = (v, size) => ((v % size) + size) % size - m;
		const x = wrap(i * 137.5 + t * (0.16 + i % 5 * 0.05) + Math.sin(t / 70 + i) * 14 - x0, w + m * 2);
		const y = wrap(i * 91.7 + t * (0.07 + i % 3 * 0.04) + Math.sin(t / 53 + i * 2) * 9 - y0, h + m * 2);
		if (Math.sin(t / 45 + i) < -0.2) continue;		// Pisca: ou está ou não está
		ctx.fillStyle = color[i % color.length];
		ctx.fillRect(px(x + x0), px(y + y0), PX, PX);
		if (glow && i % 3 === 0) light(x + x0, y + y0, 6, glow, 0.7);
	}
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
	const cols = Math.ceil(view.w / PX) + 2, rows = Math.ceil(view.h / PX) + 2, w = cols * PX, h = rows * PX;
	if (world.width !== cols || world.height !== rows) {
		world.width = cols;
		world.height = rows;
		makeEdges(cols, rows);
	}
	if (!clouds) makeClouds();
	let cx = lerp(camera.px, camera.x, k), cy = lerp(camera.py, camera.y, k);
	if (shake > 0) {
		cx = clamp(cx - Math.sin(ticks * 2.1) * shake / 4, 0, Math.max(W - view.w, 0));
		cy = clamp(cy - Math.cos(ticks * 2.7) * shake / 4, 0, Math.max(H - view.h, 0));
	}
	const x0 = Math.floor(cx / PX) * PX, y0 = Math.floor(cy / PX) * PX;

	ctx = worldCtx;
	ctx.setTransform(1 / PX, 0, 0, 1 / PX, -x0 / PX, -y0 / PX);
	ctx.imageSmoothingEnabled = false;
	ctx.fillStyle = '#000';
	ctx.fillRect(x0, y0, w, h);
	lights = [];

	// 1. Chão, água e avisos
	ctx.drawImage(map.image, 0, 0, W, H);
	map.showFountain();
	for (const e of enemies) e.showWarning();

	// 2. Tudo que tem altura, de trás para a frente
	const list = [];
	for (const o of map.objects) if (o.x < x0 + w && o.x + o.w * PX > x0 && o.y < y0 + h && o.y + o.h * PX > y0) list.push([o.key, () => showObject(o)]);
	for (const d of drops) list.push([d.y, () => d.show()]);
	for (const a of landed) list.push([a.y + (a.onWall ? 12 : 0), () => {
		if (a.stuck > 16 || a.stuck % 4 < 2) a.show(1);		// Pisca antes de sumir
	}]);
	for (const e of enemies) list.push([middle(e, k)[1], () => e.show(k)]);
	list.push([middle(player, k)[1] + player.height(k), () => player.show(k)]);	// No ar, passa na frente do que está pulando
	for (const a of [...arrows, ...enemyArrows]) list.push([middle(a, k)[1] + 10, () => a.show(k)]);
	for (const b of bits) list.push([b.y + 2, () => showBit(b)]);
	list.sort((a, b) => a[0] - b[0]);
	for (const [, show] of list) show();

	// 3. Ar, nuvens, luz
	showAir(x0, y0, w, h);
	showFront(k);
	const S = CLOUD * PX, dx = px(ticks * 0.12) % S, dy = px(ticks * 0.05) % S;
	for (let x = Math.floor((x0 - dx) / S) * S + dx; x < x0 + w; x += S) {
		for (let y = Math.floor((y0 - dy) / S) * S + dy; y < y0 + h; y += S) ctx.drawImage(clouds, x, y, S, S);
	}
	showLights();
	ctx.drawImage(edges, x0, y0, w, h);
	ctx = screen;
	return [cx - x0, cy - y0];
}

function showObject(o) {
	ctx.globalAlpha = o.alpha;
	const f = o.frames ? Math.floor(ticks / 6) % o.frames : 0;
	ctx.drawImage(o.image, (o.sx || 0) + f * o.w, 0, o.w, o.h, o.x, o.y, o.w * PX, o.h * PX);
	ctx.globalAlpha = 1;
}

// Por cima de todos: ondas e o que o laboratório quiser mostrar
function showFront() {
	for (const w of rings) {
		const t = w.age / 24;
		arcLine(w.x, w.y, 22 + w.age * 4, 22 + w.age * 4, t < 0.6 ? '#d9fff4' : '#7fd6dc', t < 0.4 ? 2 : 1);
		light(w.x, w.y - 10, 70 + 90 * t, '120,200,255', 1 - t);
	}
}

// Amplia a imagem pequena para a janela. Primeiro num múltiplo inteiro, sem borrar; depois ajusta o resto
function showWorld([dx, dy]) {
	const zoom = scale * PX, n = Math.ceil(zoom - 0.001);
	let from = world, m = 1 / PX;
	if (n <= 6 && Math.abs(n - zoom) > 0.001) {
		if (big.width !== world.width * n || big.height !== world.height * n) {
			big.width = world.width * n;
			big.height = world.height * n;
		}
		bigCtx.imageSmoothingEnabled = false;
		bigCtx.drawImage(world, 0, 0, big.width, big.height);
		from = big;
		m = n / PX;
	}
	ctx.imageSmoothingEnabled = from === big;
	ctx.drawImage(from, dx * m, dy * m, view.w * m, view.h * m, 0, 0, view.w, view.h);
	ctx.imageSmoothingEnabled = false;
}
