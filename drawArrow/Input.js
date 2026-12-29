/*
	Teclado e mouse. Para atirar: clique, puxe e solte.
*/
const DIRECTIONS = {
	KeyW: [0, -1], KeyA: [-1, 0], KeyS: [0, 1], KeyD: [1, 0],
	ArrowUp: [0, -1], ArrowLeft: [-1, 0], ArrowDown: [0, 1], ArrowRight: [1, 0],
};

class Aim {
	constructor(p) {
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
	mouse: null,		// Posição do mouse na área visível
	aim: null,			// Flecha sendo puxada
	pressed: null,		// Botão da tela em que o clique começou

	direction() {
		let x = 0, y = 0;
		for (const k of this.keys) {
			x += DIRECTIONS[k][0];
			y += DIRECTIONS[k][1];
		}
		return { x, y };
	},

	release() {
		this.keys.clear();
		this.aim = this.pressed = null;
	},
};

// Quem está jogando: a pessoa ou, no tutorial, o fantasma que demonstra (Tutorial.js)
const hands = () => mode === 'tutorial' ? ghost : input;

const canvas = document.getElementById('game');

// Posição na área visível. A mira usa esta, e não a do mundo, para a câmera andando não mexer na puxada
function toView(e) {
	const r = canvas.getBoundingClientRect();
	return { x: (e.clientX - r.left) * view.w / r.width, y: (e.clientY - r.top) * view.h / r.height };
}

addEventListener('mousedown', e => {
	if (e.button !== 0 || (e.target !== canvas && e.target !== document.body)) return;
	const p = input.mouse = toView(e);
	if (mode === 'play') input.aim = new Aim(p);
	else {
		input.pressed = buttonAt(p);
		if (mode === 'intro') setMode('menu');
	}
});

addEventListener('mousemove', e => {
	input.mouse = toView(e);
	if (input.aim) input.aim.now = input.mouse;
	dirty = true;
});

addEventListener('mouseup', e => {
	if (e.button !== 0) return;
	const { aim, pressed } = input;
	input.aim = input.pressed = null;
	if (aim) {
		aim.now = toView(e);
		if (mode === 'play' && aim.pull() > MIN_PULL) player.shoot(aim.angle(), aim.power());
	}
	else if (pressed && buttonAt(toView(e)) === pressed) pressed.action();
});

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
