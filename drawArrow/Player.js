// Aparecem sorteadas no chão e ficam guardadas. As que têm tecla encantam o próximo tiro;
// o escudo age sozinho no próximo golpe.
// chance é o peso no sorteio
const SKILLS = [
	{ id: 'pierce', name: 'Perfurante', hint: 'atravessa todos', max: 9, chance: 3, key: 'Q', glow: '184,140,255' },
	{ id: 'multi', name: 'Tiro múltiplo', hint: '7 flechas', max: 9, chance: 3, key: 'E', glow: '255,196,92' },
	{ id: 'shield', name: 'Escudo', hint: 'segura um golpe', max: 1, chance: 1 },
];

class Player {
	constructor(x, y) {
		this.x = this.px = x;		// px, py: posição no passo anterior (para suavizar o desenho)
		this.y = this.py = y;
		this.skills = { pierce: 0, multi: 0, shield: 0 };	// Cargas guardadas
		this.armed = {};			// Encantos já ativados, esperando o próximo tiro
		this.safe = 0;				// Passos sem poder morrer, depois que o escudo quebra
		this.angle = 0;
		this.steps = 0;				// Avança só quando anda (animação)
		this.moving = false;
		this.heading = 0;			// Direção em que está andando
		this.pose = { frame: 0, legs: 0, legsAngle: 0, power: null };	// Último desenho; vale enquanto o jogo está parado
	}

	get dmt() {
		return TUNE.player.hitbox;
	}

	update() {
		this.px = this.x;
		this.py = this.y;
		if (this.safe > 0) this.safe--;
		const move = input.direction();
		const size = Math.hypot(move.x, move.y);
		this.moving = size > 0;
		if (size > 0) {
			this.heading = Math.atan2(move.y, move.x);
			// O direcional do celular pode andar mais devagar; o teclado é sempre velocidade máxima
			const v = perTick(TUNE.player.speed) * Math.min(size, 1) / size;
			this.x += move.x * v;
			this.y += move.y * v;
			this.steps++;
		}
		const r = this.dmt / 2;
		this.x = clamp(this.x, r, W - r);
		this.y = clamp(this.y, r, H - r);
		map.push(this);
	}

	show(k) {
		const [x, y] = middle(this, k);
		if (mode === 'play') this.updatePose(x, y);
		const { frame, legs, legsAngle, power } = this.pose;
		drawShadow(x, y, 12);
		const bob = legs % 3 === 2 ? 1 : 0;		// O corpo sobe um pixel no meio de cada passada
		if (this.safe % 10 < 5 || mode !== 'play') {
			drawUnit('player_pernas', legs, x, y, legsAngle);
			drawUnit('player', frame, x, y, this.angle, bob);
		}
		for (const g of glows) { // Brilho curto de quando o encanto ativa
			const t = g.age / GLOW_TIME;
			ctx.strokeStyle = `rgba(${g.color},${0.8 * (1 - t)})`;
			ctx.lineWidth = 2;
			ctx.beginPath();
			ctx.ellipse(x, y, 14 + 14 * t, 9 + 9 * t, 0, 0, Math.PI * 2);
			ctx.stroke();
			light(x, y - 16, 34, g.color, 0.7 * (1 - t));
		}
		// Flecha encantada na corda
		const magic = this.armed.pierce ? SKILLS[0] : this.armed.multi ? SKILLS[1] : null;
		if (magic) light(x + Math.cos(this.angle) * 14, y + Math.sin(this.angle) * 14 - ARROW_HEIGHT - 3, 13, magic.glow, 0.6 + 0.15 * Math.sin(ticks / 6));
		if (this.skills.shield) this.showShield(x, y);
		// Força do tiro: enche em 1 segundo
		if (power !== null) {
			drawBar(x, y + 13, 30, power, power < 1 ? '#ffd975' : '#ff6a3a');
			if (power === 1) light(x + Math.cos(this.angle) * 20, y + Math.sin(this.angle) * 20 - ARROW_HEIGHT - 3, 9, '255,220,150', 0.7);
		}
	}

	// Bolha em volta do corpo
	showShield(x, y) {
		y = Math.round(y) - 15;
		x = Math.round(x);
		ctx.strokeStyle = 'rgba(150,220,255,.75)';
		ctx.fillStyle = 'rgba(120,200,255,.12)';
		ctx.lineWidth = 1.5;
		ctx.beginPath();
		ctx.ellipse(x, y, 23, 26, 0, 0, Math.PI * 2);
		ctx.fill();
		ctx.stroke();
		ctx.strokeStyle = 'rgba(240,252,255,.9)';
		ctx.lineWidth = 2;
		for (const a of [ticks / 26, ticks / 26 + Math.PI]) {
			ctx.beginPath();
			ctx.ellipse(x, y, 23, 26, 0, a, a + 0.6);
			ctx.stroke();
		}
		light(x, y, 38, '110,190,255', 0.28);
	}

	// Para onde olha e que quadro mostra. Só muda com o jogo rodando: pausado ou no fim, o mouse não gira ninguém
	updatePose(x, y) {
		const aim = input.aim;
		if (aim) {
			// Estilingue: a flecha sai para o lado oposto ao que o mouse foi puxado
			if (aim.pull() > MIN_PULL) this.angle = aim.angle();
		}
		else if (input.mouse) this.angle = Math.atan2(input.mouse.y + camera.y - y, input.mouse.x + camera.x - x);
		// As pernas seguem o movimento e o tronco segue a mira. Se anda de costas, as pernas invertem o passo
		let legs = 0, legsAngle = this.angle;
		if (this.moving) {
			const back = Math.cos(this.heading - this.angle) < -0.3, step = Math.floor(this.steps / 5) % 6;
			legs = 1 + (back ? 5 - step : step);
			legsAngle = this.heading + (back ? Math.PI : 0);
		}
		// Quadro 0: arco baixo. 1 a 4: puxando a corda, conforme a força
		this.pose = { legs, legsAngle, frame: aim ? 1 + Math.min(Math.floor(aim.power() * 3.4), 3) : 0, power: aim ? aim.power() : null };
	}

	shoot(angle, power) {
		if (drunk) angle += Math.sin(ticks / 23) * 0.15;
		const t = TUNE.player;
		// As skills se somam: com as duas carregadas, o leque inteiro sai perfurante
		const special = Boolean(this.armed.pierce);
		const amount = this.armed.multi ? t.multiArrows : 1;
		for (let i = 0; i < amount; i++) {
			const a = angle + (i - (amount - 1) / 2) * radians(t.multiAngle);
			const speed = perTick(lerp(t.minShot, t.maxShot, power));
			arrows.push(new Arrow(this.x, this.y, a, speed, special ? t.pierceHitbox : t.arrowHitbox, special));
		}
		// O leque conta como um disparo só, mas cada acerto vale: skill bem usada passa de 100% de precisão
		arrowsFired++;
		this.armed = {};
	}

	// Gasta uma carga para encantar o próximo tiro
	enchant(skill) {
		if (this.armed[skill.id] || !this.useSkill(skill.id)) return;
		this.armed[skill.id] = true;
		glows.push({ color: skill.glow, age: 0 });
	}

	useSkill(id) {
		if (!this.skills[id]) return false;
		this.skills[id]--;
		return true;
	}

	gain(skill) {
		this.skills[skill.id] = Math.min(this.skills[skill.id] + 1, skill.max);
	}

	// Levou um golpe. Só morre se não tiver escudo
	hurt() {
		if (this.safe > 0) return;
		if (!this.useSkill('shield')) return finishLevel(false);
		this.safe = seconds(1);
		rings.push({ x: this.x, y: this.y, age: 0 });
		for (const e of enemies) {
			const dx = e.x - this.x, dy = e.y - this.y, d = Math.hypot(dx, dy) || 1;
			if (d < 110) e.knockBack(dx / d, dy / d);
		}
	}
}

const GLOW_TIME = 22;
const GRAVITY = 0.007;
const MIN_PULL = 4;					// Puxada menor que isso cancela o tiro
const STUCK_TIME = 50;				// Quanto tempo a flecha fica fincada depois de cair

class Arrow {
	// speed também é a altura inicial: flecha mais rápida vai mais longe
	constructor(x, y, angle, speed, hitbox, special = false) {
		this.x = this.px = x;
		this.y = this.py = y;
		this.z = this.z0 = speed;
		this.vx = Math.cos(angle) * speed;
		this.vy = Math.sin(angle) * speed;
		this.vz = 0;
		this.angle = angle;
		this.isSpecial = special;
		this.dmt = hitbox;
		this.hits = special ? new Set() : null;	// A perfurante atravessa, mas acerta cada inimigo uma vez só
		this.isFlying = true;
		this.onWall = false;
		this.isEnemy = false;
		this.stuck = 0;
	}

	update() {
		this.px = this.x;
		this.py = this.y;
		// Em dois meios passos, para não atravessar quina de parede
		for (let i = 0; i < 2 && this.isFlying; i++) {
			this.x += this.vx / 2;
			this.y += this.vy / 2;
			if (map.stopsArrow(this.x, this.y)) {
				this.onWall = true;		// Fica fincada na altura em que bateu
				burst(this.x - this.vx, this.y - this.vy, this.height, 4, map.theme.chips, 0.6);
				this.land();
			}
		}
		this.vz -= GRAVITY;
		this.z += this.vz;
		if (this.z <= 0) this.land();
		const d = this.dmt;
		if (this.x < -d || this.x > W + d || this.y < -d || this.y > H + d) this.isFlying = false;
	}

	land() {
		if (!this.isFlying) return;
		this.isFlying = false;
		this.stuck = STUCK_TIME;
		landed.push(this);
	}

	get height() {
		return ARROW_HEIGHT * Math.max(this.z, 0) / this.z0;
	}

	show(k) {
		const [x, y] = middle(this, k), up = this.height;
		const type = this.isSpecial ? 1 : this.isEnemy ? 2 : 0, onGround = !this.isFlying && !this.onWall;
		if (!this.onWall) { // A sombra corre no chão, embaixo da flecha
			ctx.strokeStyle = SHADE;
			ctx.lineWidth = 2;
			ctx.beginPath();
			ctx.moveTo(x, y + 1);
			ctx.lineTo(x - Math.cos(this.angle) * (onGround ? 14 : 24), y + 1 - Math.sin(this.angle) * (onGround ? 14 : 24));
			ctx.stroke();
		}
		if (this.isSpecial && this.isFlying) { // Rastro da perfurante
			for (let i = 1; i < 5; i++) light(x - this.vx * i * 0.9, y - this.vy * i * 0.9 - up, 13 - i * 2, '160,130,255', 0.5 - i * 0.1);
			light(x, y - up, 20, '110,240,230', 0.9);
		}
		if (this.isEnemy && this.isFlying) light(x, y - up, 12, '255,96,56', 0.75);
		drawUnit('flecha', type + (onGround ? 3 : 0), x, y, this.angle, up);
	}
}
