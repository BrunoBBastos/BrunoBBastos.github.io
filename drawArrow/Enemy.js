class Enemy {
	constructor(x, y, v = 1, d = 20) {
		this.x = this.px = x;
		this.y = this.py = y;
		this.vel = v;
		this.dmt = d;
		this.life = this.maxLife = 1;
		this.score = 1;
		this.bonus = 0;			// Velocidade extra dada pela aura do mago
		this.angle = 0;
		this.phase = Math.floor(random(0, 60));	// Para não marcharem todos no mesmo passo
		this.type = 'soldier';
	}

	behavior() {
		this.walk();
	}

	walk() {
		const goal = map.wayTo(this, player);
		const dx = goal.x - this.x, dy = goal.y - this.y;
		const d = Math.hypot(dx, dy) || 1;
		const v = this.vel + this.bonus;
		const sep = this.separate();
		if (d > 1) this.angle = turn(this.angle, Math.atan2(dy, dx), 0.18);
		this.x += dx / d * v + sep.x;
		this.y += dy / d * v + sep.y;
		map.push(this);
	}

	// Empurra para longe dos vizinhos, para não virar um bolo só
	separate() {
		const min = this.dmt * 1.5;
		let x = 0, y = 0;
		for (const other of enemies) {
			const dx = this.x - other.x, dy = this.y - other.y;
			const d2 = dx * dx + dy * dy;
			if (d2 > 0 && d2 < min * min) {
				const d = Math.sqrt(d2);
				x += dx / d;
				y += dy / d;
			}
		}
		return { x, y };
	}

	distanceToPlayer() {
		return Math.hypot(player.x - this.x, player.y - this.y);
	}

	angleToPlayer() {
		return Math.atan2(player.y - this.y, player.x - this.x);
	}

	// Encostou em c (flecha ou player)?
	touches(c) {
		return circleSquare(c, this);
	}

	takeHit(damage) {
		this.life -= damage;
	}

	knockBack(nx, ny) {
		for (let i = 0; i < 6; i++) { // Aos poucos, para não atravessar parede
			this.x += nx * 9;
			this.y += ny * 9;
			map.push(this);
		}
	}

	// [tira de quadros, número do quadro]
	sprite() {
		return [img.soldier, this.walkFrame()];
	}

	walkFrame() {
		return Math.floor((ticks + this.phase) / 9) % 4;
	}

	// Aviso desenhado no chão, embaixo de todo mundo
	showWarning() { }

	show(k) {
		const x = lerp(this.px, this.x, k), y = lerp(this.py, this.y, k);
		const [image, frame] = this.sprite();
		this.showShadow(x, y);
		drawSprite(image, frame, x, y, this.angle);
		if (this.life < this.maxLife) {
			ctx.fillStyle = '#000';
			ctx.fillRect(x - 17, y - 34, 34, 6);
			ctx.fillStyle = '#e02020';
			ctx.fillRect(x - 16, y - 33, 32 * this.life / this.maxLife, 4);
		}
	}

	showShadow(x, y) {
		drawShadow(x, y, this.dmt * 0.55);
	}

	die() {
		currentScore += this.score;
	}
}

//////////////////////////////////////////////////////////////////
class Archer extends Enemy {
	constructor(x, y, v = 1, d = 20) {
		super(x, y, v, d);
		this.sightRadius = 300;
		this.attackSpeed = seconds(2);
		this.cooldown = this.attackSpeed;	// Entra em campo sem poder atirar
		this.aiming = false;
		this.score = 3;
		this.type = 'archer';
	}

	behavior() {
		if (this.cooldown > 0) this.cooldown--;
		// Só para e atira se não tiver parede no meio
		const sees = this.distanceToPlayer() <= this.sightRadius && map.clear(this, player, map.tall, 3);
		// Acabou de te ver: sempre leva um tempo mirando antes do primeiro tiro
		if (sees && !this.aiming) this.cooldown = Math.max(this.cooldown, seconds(0.8));
		this.aiming = sees;
		if (!this.aiming) this.walk();
		else {
			this.angle = this.angleToPlayer();
			if (this.cooldown === 0) {
				this.shoot();
				this.cooldown = this.attackSpeed;
			}
		}
	}

	shoot() {
		const arrow = new Arrow(this.x, this.y, this.angle, MIN_SHOT);
		arrow.isEnemy = true;
		enemyArrows.push(arrow);
	}

	sprite() {
		return [img.archer, this.aiming ? this.aimFrame() : this.walkFrame()];
	}

	// Puxa a corda (ou carrega a magia) no último meio segundo antes do tiro
	aimFrame() {
		return this.cooldown < seconds(0.5) ? 5 : 4;
	}
}

//////////////////////////////////////////////////////////////////
// Chega perto, mira e investe com a lança. Depois que mirou, sempre completa o golpe
const LANCE_AIM = 1;	// Segundos mirando antes de investir

class Lancer extends Enemy {
	constructor(x, y, v = 1, d = 20) {
		super(x, y, v, d);
		this.range = 95;
		this.lunge = 10;		// Velocidade da investida (dura 12 passos)
		this.reach = 44;		// Do corpo até a ponta da lança esticada
		this.state = 'walk';
		this.timer = 0;
		this.score = 2;
		this.type = 'lancer';
	}

	behavior() {
		if (this.timer > 0) this.timer--;
		switch (this.state) {
			case 'walk':
				if (this.distanceToPlayer() < this.range && map.clear(this, player, map.solid, 3)) this.setState('windup', LANCE_AIM);
				else this.walk();
				break;
			case 'windup':	// Parado, mira onde o player vai estar. A investida sai na direção final da mira
				this.angle = turn(this.angle, this.aimAhead(), 0.3);
				if (this.timer === 0) this.setState('thrust', 0.2);
				break;
			case 'thrust':
				this.advance(this.lunge);
				if (this.spearHits()) player.hurt();
				if (this.timer === 0) this.setState('recover', 0.7);
				break;
			case 'recover':
				if (this.timer === 0) this.state = 'walk';
		}
	}

	setState(state, time) {
		this.state = state;
		this.timer = seconds(time);
	}

	advance(v) {
		for (let i = 0; i < 2; i++) { // Em dois meios passos, para não atravessar quina de parede
			this.x += Math.cos(this.angle) * v / 2;
			this.y += Math.sin(this.angle) * v / 2;
			map.push(this);
		}
	}

	aimAhead() {
		const time = Math.max(this.distanceToPlayer() - this.reach, 0) / this.lunge;
		const vx = player.x - player.px, vy = player.y - player.py;
		return Math.atan2(player.y + vy * time - this.y, player.x + vx * time - this.x);
	}

	spearHits() {
		return distanceToSegment(player, this, this.angle, 0, this.reach) < player.dmt / 2 + 1;
	}

	knockBack(nx, ny) {
		super.knockBack(nx, ny);
		this.setState('recover', 0.7);
	}

	sprite() {
		return [img.lancer, this.state === 'windup' ? 4 : this.state === 'thrust' ? 5 : this.walkFrame()];
	}

	showWarning() {
		if (this.state === 'windup') drawLane(this.x, this.y, this.angle, 12, this.reach + this.lunge * 12, 5);
	}
}

//////////////////////////////////////////////////////////////////
class Mage extends Archer {
	constructor(x, y, v = 0.7, d = 28) {
		super(x, y, v, d);
		this.sightRadius = 400;
		this.score = 50;
		this.life = this.maxLife = 5;
		this.auraRadius = 300;
		this.type = 'mage';
		// Enquanto vive, invoca reforços a cada 5 segundos e meio
		this.spawnP = addMinionSpawn(this, 5.5, { soldier: 3, archer: 1 });
	}

	behavior() {
		super.behavior();
		this.spawnP.x = this.x;
		this.spawnP.y = this.y;
	}

	aura() {
		for (const other of enemies) {
			if (other.type !== 'mage' && Math.hypot(other.x - this.x, other.y - this.y) < this.auraRadius) other.bonus = 0.7;
		}
	}

	knockBack() { }

	sprite() {
		return [img.boss, this.aiming ? this.aimFrame() : this.walkFrame()];
	}

	die() {
		super.die();
		this.spawnP.stop();
	}
}

//////////////////////////////////////////////////////////////////
// Chefe das ruínas: de tempos em tempos investe em linha reta.
// Se bater numa parede fica tonto e leva dano dobrado
class Knight extends Enemy {
	constructor(x, y, v = 0.8, d = 32) {
		super(x, y, v, d);
		this.score = 60;
		this.life = this.maxLife = 14;
		this.type = 'knight';
		this.state = 'walk';
		this.timer = seconds(1.5);		// Tempo até a primeira investida
		this.spawnP = addMinionSpawn(null, 6, { soldier: 1, lancer: 1 });
	}

	behavior() {
		if (this.timer > 0) this.timer--;
		switch (this.state) {
			case 'walk':
				if (this.timer === 0 && this.distanceToPlayer() > 70 && map.clear(this, player)) this.setState('windup', 0.9);
				else if (this.distanceToPlayer() > 90) this.walk();
				else this.angle = turn(this.angle, this.angleToPlayer(), 0.06);
				break;
			case 'windup':	// Segue o player e trava a direção um pouco antes de sair
				if (this.timer > 20) this.angle = turn(this.angle, this.angleToPlayer(), 0.12);
				if (this.timer === 0) this.setState('charge', 1.6);
				break;
			case 'charge':
				this.charge();
				break;
			case 'stunned':
				if (this.timer === 0) this.setState('walk', 2.5);
		}
	}

	charge() {
		for (let i = 0; i < 2; i++) {
			this.x += Math.cos(this.angle) * 4;
			this.y += Math.sin(this.angle) * 4;
			if (map.push(this)) {
				shake = 14;
				return this.setState('stunned', 2);
			}
		}
		const out = this.x < 24 || this.x > W - 24 || this.y < 24 || this.y > H - 24;
		this.x = clamp(this.x, 24, W - 24);
		this.y = clamp(this.y, 24, H - 24);
		if (out && this.timer < seconds(1.4) || this.timer === 0) this.setState('walk', 3);
	}

	setState(state, time) {
		this.state = state;
		this.timer = seconds(time);
	}

	// O cavalo é comprido: testa ao longo do corpo, não num quadrado
	touches(c) {
		return distanceToSegment(c, this, this.angle, -16, 24) < 11 + c.dmt / 2;
	}

	takeHit(damage) {
		super.takeHit(this.state === 'stunned' ? damage * 2 : damage);
	}

	knockBack() { }

	sprite() {
		switch (this.state) {
			case 'windup': return [img.knight, 4];
			case 'charge': return [img.knight, 5 + Math.floor(ticks / 5) % 2];
			case 'stunned': return [img.knight, 7];
		}
		return [img.knight, this.walkFrame()];
	}

	showShadow(x, y) {
		for (const d of [-14, 0, 14, 26]) drawShadow(x + Math.cos(this.angle) * d, y + Math.sin(this.angle) * d, d > 20 ? 7 : 12);
	}

	showWarning() {
		if (this.state !== 'windup') return;
		// A faixa vai até onde ele vai parar: numa parede ou na borda
		let d = 40;
		const c = Math.cos(this.angle), s = Math.sin(this.angle);
		for (; d < 800; d += 8) {
			const x = this.x + c * d, y = this.y + s * d;
			if (x < 0 || x > W || y < 0 || y > H || map.solid[map.cell(x, y)]) break;
		}
		drawLane(this.x, this.y, this.angle, 40, d, 11);
	}

	show(k) {
		super.show(k);
		if (this.state !== 'stunned') return;
		for (let i = 0; i < 3; i++) { // Estrelinhas de tonto
			const a = ticks / 12 + i * Math.PI * 2 / 3;
			star(this.x + Math.cos(a) * 17, this.y - 20 + Math.sin(a) * 6, 5, true);
		}
	}

	die() {
		super.die();
		this.spawnP.stop();
	}
}

//////////////////////////////////////////////////////////////////
const ENEMY_TYPES = { soldier: Enemy, archer: Archer, lancer: Lancer, mage: Mage, knight: Knight };
const BOSSES = ['mage', 'knight'];
const ALERT_TIME = 1.5;		// Segundos de aviso antes de nascer

// Conta o tempo em passos do jogo, não em setInterval: pausou o jogo, pausou o spawn
class SpawnPoint {
	constructor(x, y, period, waves, minions) {
		this.x = x;
		this.y = y;
		this.period = period;			// segundos
		this.manyWaves = waves;
		this.minions = { ...minions };	// { soldier: 2, archer: 1 }
		this.restart();
	}

	restart() {
		this.wavesLeft = this.manyWaves;
		this.timer = seconds(this.period);
	}

	stop() {
		this.wavesLeft = 0;
	}

	get done() {
		return this.wavesLeft <= 0;
	}

	get hasBoss() {
		return BOSSES.some(b => this.minions[b]);
	}

	update() {
		if (this.done || --this.timer > 0) return;
		this.timer = seconds(this.period);
		this.wavesLeft--;
		for (const [type, amount] of Object.entries(this.minions)) {
			for (let i = 0; i < amount; i++) {
				const e = new ENEMY_TYPES[type](this.x + random(-10, 10), this.y + random(-10, 10));
				map.push(e);
				enemies.push(e);
			}
		}
		if (this.next) [this.x, this.y] = this.next();	// Já sorteia o próximo lugar, para o alerta avisar certo
	}

	// Círculo vermelho piscando na borda, cada vez mais rápido
	// Desenhado por cima da câmera: se o lugar está fora da tela, aparece na borda daquele lado
	showAlert() {
		const left = this.timer / 60, time = this.hasBoss ? ALERT_TIME * 2 : ALERT_TIME;
		if (this.done || left > time) return;
		const x = clamp(this.x - camera.x, 26, view.w - 26);
		const y = clamp(this.y - camera.y, x > view.w - 230 ? 80 : 26, view.h - 26);	// Sem cobrir as skills
		const t = 1 - left / time;
		const on = Math.floor(left * (left < 0.6 ? 12 : 6)) % 2 === 0;
		ctx.fillStyle = on ? 'rgba(255,0,0,.75)' : 'rgba(110,0,0,.35)';
		ctx.beginPath();
		ctx.arc(x, y, 20, 0, Math.PI * 2);
		ctx.fill();
		ctx.strokeStyle = on ? '#ff1010' : 'rgba(150,0,0,.7)';
		ctx.lineWidth = 3;
		ctx.beginPath();
		ctx.arc(x, y, 20 + 22 * (1 - t), 0, Math.PI * 2);
		ctx.stroke();
		drawSprite(img.alert, this.hasBoss ? 1 : 0, x, y);
	}
}

// Reforços de chefe. Com dono, nascem em volta dele; sem dono, numa borda sorteada
function addMinionSpawn(owner, period, minions) {
	const side = () => SIDES[Object.keys(SIDES)[Math.floor(random(0, 4))]]();
	const s = new SpawnPoint(...(owner ? [owner.x, owner.y] : side()), period, Infinity, minions);
	if (!owner) s.next = side;
	spawnPoints.push(s);
	return s;
}
