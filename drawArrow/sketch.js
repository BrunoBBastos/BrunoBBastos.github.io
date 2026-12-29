const TICK = 1000 / 60;			// O jogo anda sempre a 60 passos por segundo, em qualquer monitor
const UI_W = 800, UI_H = 600;		// Área das telas e botões, no meio da janela
const FREEZE_TIME = 3000;		// Quanto a tela fica parada depois de morrer ou vencer
const YELLOW = '#ffd300', GRAY = '#828282', ORANGE = '#ffa812';

const ctx = canvas.getContext('2d', { alpha: false });
const img = {};

// Cada personagem é uma tira horizontal de quadros; esta é a largura de um quadro
const FRAME = {
	player: 36, soldier: 36, archer: 36, lancer: 96, boss: 48, knight: 92,
	arrow: 34, arrowMagic: 34, arrowEnemy: 34, shield: 48, alert: 26, icons: 22, drop: 30, fonte: 132, lance: 80,
};

// Estado da partida (startLevel, em Level.js, zera tudo)
const view = { w: W, h: H };				// Quanto do mundo aparece na janela
const camera = { x: 0, y: 0, px: 0, py: 0 };	// Canto do mundo que está no canto da janela
const MIN_VIEW_W = 520, MIN_VIEW_H = 480;

let player, enemies = [], arrows = [], enemyArrows = [], drops = [], spawnPoints = [], map;
let landed = [], rings = [], glows = [];	// Só visual: flechas fincadas, onda do escudo e brilho do encanto
let shake = 0;
let lastKill = null;			// Último inimigo abatido e a flecha que pegou nele
let level = 0, playing = 0;		// Próximo level a jogar e level da partida atual
let wave = 0, waveTimer = 0, dropTimer = 0;
let currentScore = 0, enemiesK = 0, hits = 0, skillsPicked = 0, arrowsFired = 0;
let result = null;

let mode = 'intro';				// intro, menu, levels, play, paused, frozen, end
let modeSince = 0;
let ticks = 0;
let drunk = false;
let dirty = true;				// Fora da partida, só redesenha quando algo muda
let scale = 1;
let score = loadScores();

const lerp = (a, b, k) => a + (b - a) * k;
const clamp = (v, min, max) => Math.max(min, Math.min(max, v));
const random = (min, max) => min + Math.random() * (max - min);
const seconds = s => Math.round(s * 60);

////////////////////////////////////////////////////////////////
// Início

async function preload() {
	// Só carrega os temas que alguma área usa
	const names = [...new Set([...AREAS.flatMap(a => themeImages(THEMES[a.theme])), ...Object.keys(FRAME)])];
	await Promise.all([
		document.fonts.load('48px manaspc').catch(() => { }),
		...names.map(n => {
			img[n] = new Image();
			img[n].src = n + '.png';
			img[n].frame = FRAME[n];
			return img[n].decode();
		}),
	]);
}

preload().then(() => {
	resize();
	addEventListener('resize', resize);
	setMode('intro');
	setTimeout(() => mode === 'intro' && setMode('menu'), 1500);
	last = performance.now();
	requestAnimationFrame(frame);
});

function resize() {
	const dpr = Math.min(devicePixelRatio || 1, 2);
	const w = canvas.parentElement.clientWidth, h = canvas.parentElement.clientHeight;
	// Zoom em que o mundo cobre a janela inteira: numa direção ele cabe todo, na outra a câmera rola.
	// Em janela muito estreita ou muito larga, garante um mínimo visível para dar tempo de reagir
	const zoom = Math.min(Math.max(w / W, h / H), w / MIN_VIEW_W, h / MIN_VIEW_H);
	view.w = w / zoom;
	view.h = h / zoom;
	canvas.style.width = w + 'px';
	canvas.style.height = h + 'px';
	canvas.width = Math.round(w * dpr);
	canvas.height = Math.round(h * dpr);
	scale = canvas.width / view.w;
	input.aim = null;
	if (player) moveCamera(1);
	dirty = true;
}

// Leva a câmera na direção do player sem passar da borda do mundo. speed 1 = na hora
function moveCamera(speed) {
	const follow = (p, size, world) => size >= world ? (world - size) / 2 : clamp(p - size / 2, 0, world - size);
	camera.px = camera.x;
	camera.py = camera.y;
	camera.x += (follow(player.x, view.w, W) - camera.x) * speed;
	camera.y += (follow(player.y, view.h, H) - camera.y) * speed;
	if (speed === 1) {
		camera.px = camera.x;
		camera.py = camera.y;
	}
}

////////////////////////////////////////////////////////////////
// Loop: passos fixos de simulação, desenho suavizado entre eles

let last = 0, pending = 0;

function frame(now) {
	requestAnimationFrame(frame);
	pending += Math.min(now - last, 100);
	last = now;
	while (pending >= TICK) {
		pending -= TICK;
		if (mode === 'play') tick();
	}
	if (mode === 'frozen' && now - modeSince > FREEZE_TIME) setMode('end');
	if (mode === 'play' || dirty) {
		dirty = false;
		render(mode === 'play' ? pending / TICK : 1);
	}
}

function tick() {
	ticks++;
	if (input.aim) input.aim.ticks++;
	detectCollisions();
	if (mode !== 'play') return;

	for (const a of arrows) a.update();
	for (const a of enemyArrows) a.update();
	removeIf(arrows, a => !a.isFlying);
	removeIf(enemyArrows, a => !a.isFlying);
	removeIf(landed, a => --a.stuck <= 0);
	removeIf(rings, w => ++w.age > 24);
	removeIf(glows, g => ++g.age > GLOW_TIME);
	if (shake > 0) shake--;

	for (const e of enemies) {
		e.px = e.x;
		e.py = e.y;
		e.bonus = 0;
	}
	for (const e of enemies) if (e.type === 'mage') e.aura();
	map.updatePaths(player);
	for (const e of enemies) {
		e.behavior();
		if (mode !== 'play') return;	// A estocada de um lanceiro pode acabar a partida aqui
	}
	player.update();
	moveCamera(0.12);
	updateLevel();
}

////////////////////////////////////////////////////////////////
// Telas

function setMode(m) {
	mode = m;
	modeSince = performance.now();
	if (m !== 'play') input.release();
	pending = 0;
	setTouch(isTouch);
	btnPause.className = m === 'paused' ? 'resume' : '';
}

function play(n) {
	startLevel(n);
	setMode('play');
}

function pause() {
	if (mode === 'play') setMode('paused');
}

function finishLevel(victory) {
	if (mode !== 'play') return;
	const accuracy = arrowsFired ? 100 * hits / arrowsFired : 0;
	const points = victory ? Math.floor(currentScore * accuracy / 100) : 0;
	result = {
		victory, accuracy, points, level,
		record: points > score[level],
		stars: accuracy < 46 ? 1 : accuracy < 85 ? 2 : 3,
		finale: victory && level === LEVELS.length - 1,
		areaDone: victory && level % LEVELS_PER_AREA === LEVELS_PER_AREA - 1,
	};
	if (result.record) {
		score[level] = points;
		saveScores();
	}
	if (victory) level = (level + 1) % LEVELS.length;	// Zerou? Volta para a primeira
	// Se acabou neste acerto, o inimigo e a flecha voltam para a cena, como estavam no impacto
	if (victory && lastKill?.at === ticks) {
		enemies.push(lastKill.enemy);
		if (!arrows.includes(lastKill.arrow)) arrows.push(lastKill.arrow);
	}
	setMode('frozen');	// Segura a cena um pouco, para dar para ver como acabou
}

function loadScores() {
	const empty = LEVELS.map(() => 0);
	try {
		const saved = JSON.parse(localStorage.getItem('drawArrow2'));
		return empty.map((_, i) => Number(saved?.[i]) || 0);
	} catch {
		return empty;
	}
}

function saveScores() {
	try {
		localStorage.setItem('drawArrow2', JSON.stringify(score));
	} catch { }
}

class Button {
	constructor(x, y, size, label, action) {
		Object.assign(this, { x, y, size, label, action });
	}

	get text() {
		return typeof this.label === 'function' ? this.label() : this.label;
	}

	contains(p) {
		ctx.font = this.size + 'px manaspc';
		return Math.abs(p.x - this.x) < ctx.measureText(this.text).width / 2 + 16
			&& Math.abs(p.y - this.y) < this.size / 2 + 10;
	}

	show() {
		const hot = input.mouse && this.contains(toUI(input.mouse));
		write(this.text, this.x, this.y, this.size, { color: GRAY, outline: hot && YELLOW });
	}
}

const toMenu = () => setMode('menu');
const toggleDrunk = () => {
	drunk = !drunk;
	dirty = true;
};

const areaX = i => UI_W * (Math.floor(i / LEVELS_PER_AREA) * 2 + 1) / (AREAS.length * 2);

const buttons = {
	menu: [
		new Button(UI_W / 2, 100, 48, 'Clique para Jogar!', () => play(level)),
		new Button(UI_W / 2, 205, 48, 'Selecionar Level', () => setMode('levels')),
		new Button(UI_W / 2, 560, 24, () => 'Modo bêbado: ' + (drunk ? 'ligado' : 'desligado'), toggleDrunk),
	],
	levels: [
		...LEVELS.map((_, i) => new Button(areaX(i), 265 + i % LEVELS_PER_AREA * 85, 40, 'Level ' + (i % LEVELS_PER_AREA + 1), () => play(i))),
		new Button(UI_W / 2, 550, 28, 'Voltar', toMenu),
	],
	paused: [
		new Button(UI_W / 2, 330, 32, 'Continuar', () => setMode('play')),
		new Button(UI_W / 2, 390, 32, 'Menu', toMenu),
	],
	end: [
		new Button(UI_W / 2, 480, 32, () => result.finale ? 'Jogar tudo de novo' : result.victory ? 'Próximo level' : 'Tentar de novo', () => play(level)),
		new Button(UI_W / 2, 535, 28, 'Menu', toMenu),
	],
};

// Meio segundo de trava no fim da partida, para o último tiro não clicar num botão
const locked = () => mode === 'end' && performance.now() - modeSince < 500;

function buttonAt(p) {
	return !locked() && buttons[mode]?.find(b => b.contains(toUI(p))) || null;
}

const keyActions = {
	intro: { Space: toMenu, Enter: toMenu, Escape: toMenu },
	menu: { Enter: () => play(level), KeyB: toggleDrunk },
	levels: { Escape: toMenu },
	play: {
		KeyQ: () => player.enchant(SKILLS[0]), KeyE: () => player.enchant(SKILLS[1]),
		Escape: pause, KeyP: pause, KeyB: toggleDrunk,
	},
	paused: { Escape: () => setMode('play'), KeyP: () => setMode('play'), Enter: () => setMode('play') },
	end: { Escape: toMenu, Enter: () => locked() || play(level) },
};

////////////////////////////////////////////////////////////////
// Desenho

function write(text, x, y, size, { color = GRAY, outline, weight = 7, align = 'center', font = 'manaspc' } = {}) {
	ctx.font = `${size}px ${font}`;
	ctx.textAlign = align;
	ctx.textBaseline = 'middle';
	ctx.fillStyle = color;
	// A manaspc não tem as letras acentuadas: tira o acento só na hora de desenhar
	if (font === 'manaspc') text = text.normalize('NFD').replace(/[\u0300-\u036f]/g, '');
	const lines = text.split('\n'), step = size * 1.3;
	y -= (lines.length - 1) * step / 2;
	for (const line of lines) {
		if (outline) {
			ctx.strokeStyle = outline;
			ctx.lineWidth = weight;
			ctx.lineJoin = 'round';
			ctx.strokeText(line, x, y);
		}
		ctx.fillText(line, x, y);
		y += step;
	}
}

function drawSprite(image, frame, x, y, angle = 0, dx = 0) {
	const w = image.frame, h = image.height;
	ctx.save();
	ctx.translate(x, y);
	ctx.rotate(angle);
	ctx.drawImage(image, frame * w, 0, w, h, dx - w / 2, -h / 2, w, h);
	ctx.restore();
}

function drawShadow(x, y, r) {
	ctx.fillStyle = 'rgba(16,40,34,.35)';
	ctx.beginPath();
	ctx.ellipse(x + 1, y + 4, r * 1.1, r, 0, 0, Math.PI * 2);
	ctx.fill();
}

// Faixa vermelha no chão mostrando por onde o golpe vai passar
function drawLane(x, y, angle, from, to, half) {
	ctx.save();
	ctx.translate(x, y);
	ctx.rotate(angle);
	ctx.fillStyle = `rgba(255,50,30,${ticks % 10 < 5 ? 0.42 : 0.24})`;
	ctx.fillRect(from, -half, to - from, half * 2);
	ctx.restore();
}

// Leque vermelho no chão, o aviso do golpe de perto
function drawFan(x, y, angle, reach, arc) {
	ctx.fillStyle = `rgba(255,50,30,${ticks % 10 < 5 ? 0.42 : 0.24})`;
	ctx.beginPath();
	ctx.moveTo(x, y);
	ctx.arc(x, y, reach, angle - arc / 2, angle + arc / 2);
	ctx.fill();
}

// Telas e botões são desenhados numa área de 800x600, ampliada ou reduzida para caber na janela
const uiScale = () => Math.min(view.w / UI_W, view.h / UI_H);
const uiX = () => (view.w - UI_W * uiScale()) / 2;
const uiY = () => (view.h - UI_H * uiScale()) / 2;
const toUI = p => ({ x: (p.x - uiX()) / uiScale(), y: (p.y - uiY()) / uiScale() });

function render(k) {
	ctx.setTransform(scale, 0, 0, scale, 0, 0);
	ctx.imageSmoothingEnabled = false;	// Pixel art nítida
	ctx.fillStyle = '#000';
	ctx.fillRect(0, 0, view.w, view.h);
	if (mode === 'play' || mode === 'paused' || mode === 'frozen' || mode === 'end') {
		renderGame(k);
	}
	ctx.save();
	ctx.translate(uiX(), uiY());
	ctx.scale(uiScale(), uiScale());
	screens[mode]?.();
	for (const b of buttons[mode] || []) b.show();
	ctx.restore();
}

function renderGame(k) {
	ctx.save();
	if (drunk) {
		const t = ticks / 60;
		ctx.translate(view.w / 2, view.h / 2);
		ctx.rotate(Math.sin(t * 0.9) * 0.05);
		ctx.scale(1.1 + Math.sin(t * 0.6) * 0.03, 1.1 + Math.cos(t * 0.7) * 0.03);
		ctx.translate(-view.w / 2 + Math.sin(t * 1.3) * 10, -view.h / 2 + Math.cos(t) * 8);
	}
	// Arredonda para o pixel da tela, senão a pixel art treme quando a câmera anda
	const snap = v => Math.round(v * scale) / scale;
	ctx.translate(-snap(lerp(camera.px, camera.x, k)), -snap(lerp(camera.py, camera.y, k)));
	if (shake > 0) ctx.translate(Math.sin(ticks * 2.1) * shake / 4, Math.cos(ticks * 2.7) * shake / 4);
	ctx.drawImage(map.image, 0, 0);
	map.showFountain();
	for (const e of enemies) e.showWarning();
	for (const d of drops) d.show();
	for (const a of landed) {
		ctx.globalAlpha = Math.min(a.stuck / 20, 1);
		a.show(1);
	}
	ctx.globalAlpha = 1;
	for (const e of enemies) e.show(k);
	player.show(k);
	for (const a of arrows) a.show(k);
	for (const a of enemyArrows) a.show(k);
	for (const w of rings) {
		ctx.strokeStyle = `rgba(154,212,255,${1 - w.age / 24})`;
		ctx.lineWidth = 5;
		ctx.beginPath();
		ctx.arc(w.x, w.y, 22 + w.age * 4, 0, Math.PI * 2);
		ctx.stroke();
	}
	ctx.restore();

	if (drunk) { // Visão dupla
		ctx.globalAlpha = 0.35;
		ctx.drawImage(canvas, 12 + Math.sin(ticks / 40) * 10 , 4, view.w, view.h);
		ctx.globalAlpha = 1;
	}

	for (const p of spawnPoints) p.showAlert();
	showSkills();
}

// Skills guardadas: o desenho e uma bolinha por carga; borda amarela = próximo tiro encantado. Durante a partida não aparece texto nenhum
function showSkills() {
	if (isTouch) skillButtons.forEach((b, i) => {
		const { id } = SKILLS[i], armed = Boolean(player.armed[id]);
		b.disabled = !player.skills[id] && !armed;
		b.classList.toggle('armed', armed);
	});
	SKILLS.forEach((s, i) => {
		const n = player.skills[s.id], armed = player.armed[s.id], x = view.w - 176 + i * 56, y = 10;
		ctx.fillStyle = 'rgba(12,18,24,.62)';
		ctx.fillRect(x, y, 52, 34);
		ctx.strokeStyle = armed ? YELLOW : n ? '#9ad4ff' : 'rgba(255,255,255,.2)';
		ctx.lineWidth = 2;
		ctx.strokeRect(x + 1, y + 1, 50, 32);
		ctx.globalAlpha = n || armed ? 1 : 0.35;
		drawSprite(img.icons, i, x + 17, y + 17);
		ctx.fillStyle = '#9ad4ff';
		for (let c = 0; c < n; c++) ctx.fillRect(x + 31 + c % 3 * 6, y + 9 + Math.floor(c / 3) * 6, 4, 4);
		ctx.globalAlpha = 1;
	});
}

function star(x, y, size, on) {
	ctx.beginPath();
	for (let i = 0; i < 10; i++) {
		const a = -Math.PI / 2 + i * Math.PI / 5, d = i % 2 ? size * 0.45 : size;
		ctx.lineTo(x + Math.cos(a) * d, y + Math.sin(a) * d);
	}
	ctx.closePath();
	ctx.fillStyle = on ? ORANGE : '#444';
	ctx.fill();
}

function shade() {
	ctx.fillStyle = 'rgba(0,0,0,.72)';
	ctx.fillRect(-uiX() / uiScale(), -uiY() / uiScale(), view.w / uiScale(), view.h / uiScale());
}

const screens = {
	intro() {
		write('DRAW\nARROW', UI_W / 2, UI_H / 2, 80, { color: YELLOW });
	},
	menu() {
		write(levelName(level), UI_W / 2, 146, 20, { color: YELLOW });
		write(isTouch
			? 'Mover: arraste no lado esquerdo\nAtirar: puxe e solte no lado direito\nSegurar 1 segundo = tiro mais forte\nPegue skills no chão e toque nos botões para usar'
			: 'Mover: W, A, S, D\nAtirar: clique, arraste e solte\nSegurar 1 segundo = tiro mais forte\nPegue skills no chão: Q e E encantam o próximo tiro\nPausar: Esc', UI_W / 2, 325, 22);
		const y = 480;
		SKILLS.forEach((s, i) => {
			const x = UI_W / 2 + (i - 1) * 215;
			ctx.save();
			ctx.translate(x, y - 34);
			ctx.scale(2, 2);
			drawSprite(img.icons, i, 0, 0);
			ctx.restore();
			write(`${s.name}${s.key && !isTouch ? ` (${s.key})` : ''}\n${s.hint}`, x, y + 16, 18, { color: '#b8b8b8' });
		});
	},
	levels() {
		write('Score: ' + score.reduce((a, b) => a + b), UI_W / 2, 80, 40, { color: YELLOW });
		AREAS.forEach((a, i) => write(a.name, areaX(i * LEVELS_PER_AREA), 180, 32, { color: '#fff' }));
		score.forEach((s, i) => s && write(String(s), areaX(i) + 105, 265 + i % LEVELS_PER_AREA * 85, 20, { color: YELLOW, align: 'left' }));
	},
	paused() {
		shade();
		write('Pausa', UI_W / 2, 220, 64, { color: YELLOW });
	},
	end() {
		const r = result;
		shade();
		write(r.finale ? 'Você zerou!' : r.areaDone ? 'Área concluída!' : r.victory ? 'Vitória!' : 'Game Over', UI_W / 2, 90, 56, { color: YELLOW });
		if (r.victory) for (let i = 0; i < 3; i++) star(UI_W / 2 + (i - 1) * 60, 165, 24, i < r.stars);
		const rows = [
			['Inimigos derrotados', enemiesK],
			['Skills coletadas', skillsPicked],
			['Flechas disparadas', arrowsFired],
			['Precisão', r.accuracy.toFixed(0) + '%'],
			['Pontuação', currentScore],
			[r.record ? 'Novo recorde!' : 'Pontos da partida', r.points],
		];
		rows.forEach(([label, value], i) => {
			const y = 225 + i * 34, color = i === 5 ? YELLOW : '#fff';
			write(label, UI_W / 2 - 190, y, 22, { color, align: 'left' });
			write(String(value), UI_W / 2 + 190, y, 22, { color, align: 'right' });
		});
	},
};
