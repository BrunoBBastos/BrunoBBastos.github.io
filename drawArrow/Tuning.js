/*
	Todos os números de balanceamento do jogo.
	Distâncias em pixels, tempos em segundos, velocidades em pixels por segundo e giros em graus por segundo.
	O jogo lê daqui a cada passo, então dá para mudar com a partida rodando.
	space é a distância que cada um tenta manter dos outros inimigos; wallSpace, das paredes.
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
		jumpDistance: 160,	// Salto: distância, duração e quanto tempo ainda fica intocável depois de pousar
		jumpTime: 0.4,
		jumpSafe: 0.12,
	},
	soldier: { speed: 60, hitbox: 20, life: 1, space: 30, wallSpace: 0 },
	archer: {
		speed: 60, hitbox: 20, life: 1, space: 30, wallSpace: 0,
		range: 300,			// A que distância para e atira
		cooldown: 2,		// Tempo entre tiros
		aim: 0.8,			// Mira mínima quando acaba de te ver
		arrowSpeed: 420,
		arrowHitbox: 5,
	},
	lancer: {
		speed: 60, hitbox: 20, life: 1, space: 30, wallSpace: 0,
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
		speed: 42, hitbox: 28, life: 5, space: 42, wallSpace: 0,
		range: 400, cooldown: 2, aim: 0.8, arrowSpeed: 520, arrowHitbox: 5,
		auraRadius: 300, auraSpeed: 42,		// Velocidade extra de quem está perto
	},
	knight: {
		speed: 160, life: 14, space: 56, wallSpace: 36,
		hitbox: 35,			// Largura do cavalo
		range: 0,			// Distância mínima para investir
		runway: 130,		// Pista livre que ele exige à frente antes de sair
		aim: 0.5,
		lock: 0.33,			// Fim da mira em que a direção já não muda
		turnSpeed: 410,
		attackSpeed: 480,
		attackTime: 1.6,
		stun: 2,			// Tonto depois de bater na parede
		rest: 2,			// Tempo até a próxima investida
		// Golpe em leque, para quem chega perto: acerta tudo de uma vez, num instante só
		sweepRange: 75,		// A que distância troca a investida pelo leque
		sweepAim: 0.5,		// Carregamento
		sweepRest: 1,		// Tempo entre um leque e outro
		sweepReach: 90,
		sweepArc: 140,		// Abertura em graus
	},
};

const perTick = v => v / 60;
const radians = g => g * Math.PI / 180;
