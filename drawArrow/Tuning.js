/*
	Todos os números de balanceamento do jogo.
	Distâncias em pixels, tempos em segundos, velocidades em pixels por segundo e giros em graus por segundo.
	O jogo lê daqui a cada passo, então dá para mudar com a partida rodando.
*/
const TUNE = {
	player: {
		speed: 180,
		hitbox: 20,
		charge: 1,			// Tempo para encher a força do tiro
		minShot: 420,		// Velocidade da flecha com a força vazia e cheia
		maxShot: 720,
		arrowHitbox: 5,
		pierceHitbox: 15,
		multiArrows: 7,
		multiAngle: 8,		// Graus entre as flechas do leque
	},
	soldier: { speed: 60, hitbox: 20, life: 1 },
	archer: {
		speed: 60, hitbox: 20, life: 1,
		range: 300,			// A que distância para e atira
		cooldown: 2,		// Tempo entre tiros
		aim: 0.8,			// Mira mínima quando acaba de te ver
		arrowSpeed: 420,
		arrowHitbox: 5,
	},
	lancer: {
		speed: 60, hitbox: 20, life: 1,
		range: 95,			// A que distância começa a mirar
		aim: 1,				// Tempo mirando, parado
		turnSpeed: 55,		// Quanto a mira gira por segundo na direção do player
		lead: 0.5,			// Antecipação: 0 mira onde o player está, 1 onde ele vai estar
		attackSpeed: 600,	// Velocidade da investida
		attackTime: 0.2,	// Duração da investida
		reach: 44,			// Do corpo até a ponta da lança esticada
		spearWidth: 2,		// Largura da lança que machuca
		rest: 0.7,			// Descanso depois do golpe
		follow: 1,			// Depois do descanso, tempo só seguindo o player antes de poder atacar de novo
	},
	mage: {
		speed: 42, hitbox: 28, life: 5,
		range: 400, cooldown: 2, aim: 0.8, arrowSpeed: 520, arrowHitbox: 5,
		auraRadius: 300, auraSpeed: 42,		// Velocidade extra de quem está perto
	},
	knight: {
		speed: 140, life: 14,
		hitbox: 22,			// Largura do cavalo
		range: 70,			// Distância mínima para investir
		aim: 0.5,
		lock: 0.33,			// Fim da mira em que a direção já não muda
		turnSpeed: 410,
		attackSpeed: 480,
		attackTime: 1.6,
		stun: 2,			// Tonto depois de bater na parede
		rest: 3,			// Tempo até a próxima investida
	},
};

const perTick = v => v / 60;
const radians = g => g * Math.PI / 180;
