/*
	Teclado, mouse e toque.
	Mouse: clique, puxe e solte. Toque: metade esquerda da tela anda, metade direita puxa a flecha.
*/
const DIRECTIONS = {
	KeyW: [0, -1], KeyA: [-1, 0], KeyS: [0, 1], KeyD: [1, 0],
	ArrowUp: [0, -1], ArrowLeft: [-1, 0], ArrowDown: [0, 1], ArrowRight: [1, 0],
};

class Aim {
	constructor(id, p) {
		this.id = id;
		this.start = this.now = p;
		this.ticks = 0;
	}
	pull() {
		return Math.hypot(this.start.x - this.now.x, this.start.y - this.now.y);
	}
	angle() {
		return Math.atan2(this.start.y - this.now.y, this.start.x - this.now.x);
	}
	power() {
		return Math.min(this.ticks / Math.max(seconds(TUNE.player.charge), 1), 1);
	}
}

const input = {
	keys: new Set(),
	mouse: null,		// Posição do mouse na área visível (null no toque)
	aim: null,			// Flecha sendo puxada
	stick: null,		// Direcional do toque
	pressed: null,		// Botão da tela em que o clique começou

	direction() {
		if (this.stick) return this.stick;
		let x = 0, y = 0;
		for (const k of this.keys) {
			x += DIRECTIONS[k][0];
			y += DIRECTIONS[k][1];
		}
		return { x, y };
	},

	release() {
		this.keys.clear();
		this.aim = this.stick = this.pressed = null;
		stickEl.hidden = true;
	},
};

// Quem está jogando: a pessoa ou, no tutorial, o fantasma que demonstra (Tutorial.js)
const hands = () => mode === 'tutorial' ? ghost : input;

const canvas = document.getElementById('game');
const stickEl = document.getElementById('stick');
const touchEl = document.getElementById('touch');
const btnPause = document.getElementById('btnPause');
const skillButtons = [...document.querySelectorAll('.skill')];
let isTouch = matchMedia('(pointer: coarse)').matches;

// Posição na área visível. A mira usa esta, e não a do mundo, para a câmera andando não mexer na puxada
function toView(e) {
	const r = canvas.getBoundingClientRect();
	return { x: (e.clientX - r.left) * view.w / r.width, y: (e.clientY - r.top) * view.h / r.height };
}

addEventListener('pointerdown', e => {
	if (e.button !== 0 || (e.target !== canvas && e.target !== document.body)) return;
	const p = toView(e);
	setTouch(e.pointerType === 'touch');
	input.mouse = isTouch ? null : p;

	if (mode !== 'play') {
		input.pressed = buttonAt(p);
		if (mode === 'intro') setMode('menu');
	}
	else if (isTouch && e.clientX < innerWidth / 2) {
		if (input.stick) return;
		input.stick = { id: e.pointerId, x0: e.clientX, y0: e.clientY, x: 0, y: 0 };
		stickEl.style.left = e.clientX + 'px';
		stickEl.style.top = e.clientY + 'px';
		stickEl.firstElementChild.style.transform = '';
		stickEl.hidden = false;
	}
	else if (!input.aim) input.aim = new Aim(e.pointerId, p);
});

addEventListener('pointermove', e => {
	const p = toView(e), { aim, stick } = input;
	if (e.pointerType !== 'touch') input.mouse = p;
	if (aim && aim.id === e.pointerId) aim.now = p;
	if (stick && stick.id === e.pointerId) {
		const dx = e.clientX - stick.x0, dy = e.clientY - stick.y0;
		const d = Math.hypot(dx, dy), k = d > 0 ? Math.min(d, 40) / d : 0;
		stick.x = d < 6 ? 0 : dx * k / 40;
		stick.y = d < 6 ? 0 : dy * k / 40;
		stickEl.firstElementChild.style.transform = `translate(${dx * k}px, ${dy * k}px)`;
	}
	dirty = true;
});

addEventListener('pointerup', e => {
	const { aim, stick } = input;
	if (stick && stick.id === e.pointerId) {
		input.stick = null;
		stickEl.hidden = true;
	}
	if (aim && aim.id === e.pointerId) {
		aim.now = toView(e);
		input.aim = null;
		if (mode === 'play' && aim.pull() > MIN_PULL) player.shoot(aim.angle(), aim.power());
	}
	else if (input.pressed) {
		const b = input.pressed;
		input.pressed = null;
		if (buttonAt(toView(e)) === b) b.action();
	}
});

addEventListener('pointercancel', () => input.release());
addEventListener('contextmenu', e => e.preventDefault());

addEventListener('keydown', e => {
	if (e.ctrlKey || e.metaKey || e.altKey || e.target.matches?.('input, select, textarea')) return;
	if (DIRECTIONS[e.code]) input.keys.add(e.code);
	else if (!['KeyQ', 'KeyE', 'Space', 'Escape', 'Enter', 'KeyP', 'KeyB'].includes(e.code)) return;
	e.preventDefault();
	if (e.repeat) return;
	keyActions[mode]?.[e.code]?.();
	dirty = true;
});
addEventListener('keyup', e => input.keys.delete(e.code));

// Saiu da aba ou da janela: pausa em vez de morrer escondido
addEventListener('blur', () => pause());
document.addEventListener('visibilitychange', () => document.hidden && pause());

btnPause.addEventListener('click', () => mode === 'paused' ? setMode('play') : pause());
skillButtons.forEach((b, i) => b.addEventListener('pointerdown', () => mode === 'play' && player.use(SKILLS[i])));

function setTouch(on) {
	isTouch = on;
	document.body.classList.toggle('touch', on);
	touchEl.hidden = !on || (mode !== 'play' && mode !== 'paused');
	dirty = true;
}
