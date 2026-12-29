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
		this.pose = { frame: 0, power: null };	// Último desenho; vale enquanto o jogo está parado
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
		if (size > 0) {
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
		const x = lerp(this.px, this.x, k), y = lerp(this.py, this.y, k);
		if (mode === 'play') this.updatePose(x, y);
		const { frame, power } = this.pose;
		drawShadow(x, y, 11);
		if (this.safe % 10 < 5 || mode !== 'play') drawSprite(img.player, frame, x, y, this.angle);
		for (const g of glows) { // Brilho curto de quando o encanto ativa
			const t = g.age / GLOW_TIME;
			ctx.strokeStyle = `rgba(${g.color},${0.75 * (1 - t)})`;
			ctx.lineWidth = 3;
			ctx.beginPath();
			ctx.arc(x, y, 14 + 12 * t, 0, Math.PI * 2);
			ctx.stroke();
		}
		if (this.skills.shield) drawSprite(img.shield, Math.floor(ticks / 6) % 4, x, y);

		if (power !== null) {
			// Força do tiro: enche em 1 segundo
			ctx.fillStyle = 'rgba(0,0,0,.55)';
			ctx.fillRect(x - 17, y + 26, 34, 6);
			ctx.fillStyle = power < 1 ? '#ffd300' : '#ff5a1f';
			ctx.fillRect(x - 16, y + 27, 32 * power, 4);
		}
	}

	// Para onde olha e que quadro mostra. Só muda com o jogo rodando: pausado ou no fim, o mouse não gira ninguém
	updatePose(x, y) {
		const aim = input.aim;
		if (aim) {
			// Estilingue: a flecha sai para o lado oposto ao que o mouse foi puxado
			if (aim.pull() > MIN_PULL) this.angle = aim.angle();
		}
		else if (input.mouse) this.angle = Math.atan2(input.mouse.y + camera.y - y, input.mouse.x + camera.x - x);
		this.pose.power = aim ? aim.power() : null;
		// Quadros 0 a 3: andando. 4 a 6: puxando a corda, conforme a força
		this.pose.frame = aim ? 4 + Math.min(Math.floor(aim.power() * 3), 2) : Math.floor(this.steps / 7) % 4;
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
		this.z = speed;
		this.vx = Math.cos(angle) * speed;
		this.vy = Math.sin(angle) * speed;
		this.vz = 0;
		this.angle = angle;
		this.isSpecial = special;
		this.dmt = hitbox;
		this.hits = special ? new Set() : null;	// A perfurante atravessa, mas acerta cada inimigo uma vez só
		this.isFlying = true;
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
			if (map.stopsArrow(this.x, this.y)) this.land();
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

	show(k) {
		const sprite = this.isSpecial ? img.arrowMagic : this.isEnemy ? img.arrowEnemy : img.arrow;
		// O desenho tem a ponta na borda direita, e a posição da flecha é a ponta
		drawSprite(sprite, 0, lerp(this.px, this.x, k), lerp(this.py, this.y, k), this.angle, -sprite.width / 2);
	}
}
