"""Contenido de la sección de teoría y utilidades para explorar escalas."""
from .analyzer import NOTE_NAMES
from .reverse import DEGREE_NAMES, MODES

LESSONS = [
    {"id": "intervalos", "category": "Fundamentos", "title": "Intervalos",
     "summary": "La distancia entre dos notas, medida en semitonos (1 traste = 1 semitono).",
     "body": [
         "Todo en música se construye con intervalos. Un semitono es un traste; un tono son dos.",
         "Nombres útiles: 2ª menor (1), 2ª mayor (2), 3ª menor (3), 3ª mayor (4), 4ª justa (5), "
         "trítono (6), 5ª justa (7), 6ª menor (8), 6ª mayor (9), 7ª menor (10), 7ª mayor (11), octava (12).",
         "La 3ª define el carácter: 3ª menor = sonido oscuro/triste, 3ª mayor = sonido brillante."],
     "example": "Desde E: E→G es 3ª menor (3 semitonos), E→G# es 3ª mayor (4), E→B es 5ª justa (7).",
     "tip": "En una cuerda, subir 12 trastes siempre da la misma nota una octava arriba."},
    {"id": "escalas", "category": "Fundamentos", "title": "Escalas y grados",
     "summary": "Una escala es un subconjunto de las 12 notas; cada nota es un grado.",
     "body": [
         "La escala mayor tiene la fórmula de tonos T-T-S-T-T-T-S (S = semitono). Sus grados son 1 2 3 4 5 6 7.",
         "Para comparar escalas se usan fórmulas relativas a la mayor: la menor natural es 1 2 b3 4 5 b6 b7.",
         "Los grados 'b' (bemol) se bajan un semitono respecto de la mayor. Esos grados alterados son los que "
         "le dan color a cada escala."],
     "example": "E mayor: E F# G# A B C# D#. E menor natural: E F# G A B C D.",
     "tip": "Aprender escalas por fórmula (grados) en vez de por notas te permite transportar a cualquier tono."},
    {"id": "tonalidad", "category": "Fundamentos", "title": "Tonalidad, tónica y centro tonal",
     "summary": "La tónica es la nota 'casa' a la que todo quiere volver.",
     "body": [
         "Una canción tiene un centro tonal: la nota donde descansa. El analizador lo infiere por las notas "
         "graves más frecuentes y dónde empiezan los compases.",
         "Tonalidades relativas comparten notas: E frigio, C mayor y A menor usan las mismas 7 notas; "
         "lo que cambia es cuál suena como 'casa'.",
         "En metal la tónica suele ser la cuerda al aire más grave (E, D, C#, B...), tocada como pedal."],
     "example": "Si el riff vuelve siempre a la nota E grave y usa b2 (F), es E frigio, no C mayor.",
     "tip": "Escucha en qué nota 'terminaría' el riff para encontrar la tónica."},
    {"id": "modos", "category": "Escalas y modos", "title": "Los 7 modos",
     "summary": "Cada modo es la escala mayor empezando en otro grado; cambia el color, no las notas.",
     "body": [
         "Jónico (mayor) · Dórico (menor con 6ª mayor) · Frigio (menor con b2) · Lidio (mayor con #4) · "
         "Mixolidio (mayor con b7) · Eólico (menor natural) · Locrio (b2 y b5).",
         "Brillantes: lidio > jónico > mixolidio. Oscuros: dórico > eólico > frigio > locrio.",
         "El grado 'característico' es el que distingue al modo de su vecino: b2 en frigio, 6ª en dórico, "
         "#4 en lidio, b7 en mixolidio, b5 en locrio."],
     "example": "A partir de la escala mayor de C: D dórico, E frigio, F lidio, G mixolidio, A eólico, B locrio.",
     "tip": "Toca un pedal en E y sube por E frigio, luego por E eólico: lo único que cambia es la b2 vs 2."},
    {"id": "frigio", "category": "Escalas y modos", "title": "Frigio y frigio dominante",
     "summary": "El sonido oscuro y 'español' del metal: la b2 sobre la tónica.",
     "body": [
         "Frigio: 1 b2 b3 4 5 b6 b7. El semitono entre tónica y 2ª crea tensión inmediata.",
         "Frigio dominante: 1 b2 3 4 5 b6 b7. Igual pero con 3ª mayor; suena flamenco/árabe/neoclásico.",
         "Se usa mucho en thrash y death metal: riffs que saltan de la tónica a la b2 y vuelven."],
     "example": "E frigio: E F G A B C D. El riff E-F-E-G es puro frigio.",
     "tip": "Si tu riff tiene un semitono sobre la tónica, probablemente sea frigio."},
    {"id": "menor-armonica", "category": "Escalas y modos", "title": "Menor armónica y melódica",
     "summary": "Menor natural con la 7ª subida (sensible): el sonido clásico/neoclásico.",
     "body": [
         "Menor armónica: 1 2 b3 4 5 b6 7. El salto b6→7 (3 semitonos) es su sello.",
         "La 7ª natural a un semitono de la tónica crea la sensible, que resuelve fuerte a la tónica.",
         "Menor melódica: 1 2 b3 4 5 6 7, más suave. Se usa en jazz y solos."],
     "example": "A menor armónica: A B C D E F G#. El acorde E mayor (dominante) sale de ahí.",
     "tip": "Es la base del metal neoclásico (Malmsteen, Mercyful Fate)."},
    {"id": "pentatonicas", "category": "Escalas y modos", "title": "Pentatónicas y blues",
     "summary": "Escalas de 5 notas, la base del rock y del solo.",
     "body": [
         "Pentatónica menor: 1 b3 4 5 b7. Sin semitonos, por eso 'no desafina' sobre casi todo.",
         "Pentatónica mayor: 1 2 3 5 6. Escala blues: pentatónica menor + b5 (la 'blue note').",
         "Para solos, empezar por la pentatónica y añadir notas de la escala completa para dar color."],
     "example": "E pentatónica menor: E G A B D. Blues: E G A Bb B D.",
     "tip": "Las pentatónicas tienen 5 posiciones en el mástil; aprendelas por formas."},
    {"id": "acordes", "category": "Armonía", "title": "Acordes y tríadas",
     "summary": "Un acorde apila terceras sobre una nota raíz.",
     "body": [
         "Tríada mayor: 1 3 5. Menor: 1 b3 5. Disminuida: 1 b3 b5. Suspendida: 1 4 5.",
         "Con 7ª: m7 (1 b3 5 b7), dom7 (1 3 5 b7), maj7 (1 3 5 7).",
         "Cada grado de una escala puede ser la raíz de un acorde construido solo con notas de esa escala."],
     "example": "En E menor natural: Em, F#dim, G, Am, Bm, C, D.",
     "tip": "En metal casi no se usan terceras: se tocan quintas (power chords)."},
    {"id": "power-chords", "category": "Armonía", "title": "Power chords y octavas",
     "summary": "Raíz + quinta (+ octava): potentes y sin 3ª, así que ni mayor ni menor.",
     "body": [
         "Un power chord (5) son solo 1 y 5. Con distorsión alta las terceras suenan sucias; la quinta no.",
         "Al no tener 3ª, la escala decide el carácter: la tonalidad la dan las notas que los rodean.",
         "Duplicar a la octava da más cuerpo y es típico de riffs y melodías en metal."],
     "example": "E5 = cuerda 6 al aire + cuerda 5 traste 2. Forma móvil: mismo dibujo subiendo trastes.",
     "tip": "Deja la cuerda de arriba para una nota solista cuando quieras variar sin cambiar de acorde."},
    {"id": "progresiones", "category": "Armonía", "title": "Progresiones y números romanos",
     "summary": "Describir acordes por su grado hace que se entiendan en cualquier tonalidad.",
     "body": [
         "Mayúscula = acorde mayor, minúscula = menor. En una tonalidad menor: i, bIII, iv, v, bVI, bVII.",
         "Progresiones típicas en metal: i – bVII – bVI (Em D C), i – bVI – bVII, i – bII (frigio).",
         "El analizador convierte el bajo de cada compás a grados para mostrarte el patrón independiente del tono."],
     "example": "Em – C – D = i – bVI – bVII. Transportada a A menor sería Am – F – G.",
     "tip": "Cuando compongas, piensa primero en grados y luego elige el tono que le quede cómodo a tu afinación."},
    {"id": "tritono", "category": "Armonía", "title": "El trítono",
     "summary": "6 semitonos: el intervalo más inestable (el 'diabolus in musica').",
     "body": [
         "Divide la octava en dos partes iguales; no suena ni consonante ni resuelto.",
         "En frigio y locrio aparece naturalmente entre 1 y b5. Black Sabbath y Slayer lo explotan.",
         "Se resuelve moviendo un semitono hacia dentro o fuera."],
     "example": "E-Bb o E-B#. Toca E y Bb juntas: la tensión es inmediata.",
     "tip": "Un riff con tritono repetido se siente amenazante aun sin velocidad."},
    {"id": "cromatismo", "category": "Recursos", "title": "Cromatismo",
     "summary": "Moverse por semitonos, incluso fuera de la escala.",
     "body": [
         "Una línea cromática sube o baja trasteando uno por uno. Genera tensión por usar notas 'prohibidas'.",
         "Funciona como puente entre dos notas de la escala o como adorno antes de llegar a la tónica.",
         "Slayer lo usa al máximo en riffs rápidos."],
     "example": "E F F# G G# A, en un traste por cuerda.",
     "tip": "Termina siempre la línea cromática en una nota fuerte de la escala."},
    {"id": "palm-mute", "category": "Recursos", "title": "Palm mute y dinámica",
     "summary": "Apoyar el canto de la mano en las cuerdas para acortar y endurecer la nota.",
     "body": [
         "Da el 'chug' típico. Alternar palm mute con notas abiertas crea acentos y groove.",
         "Un riff = patrón de notas + patrón de palm mute: ambos construyen el ritmo.",
         "Los acentos (notas abiertas) suelen caer en tiempos fuertes o en el último golpe de un patrón."],
     "example": "Chug en E con 8ª semicorcheas muteadas y un E5 abierto al final del compás.",
     "tip": "Varía qué notas quedan abiertas para que no suene monótono."},
    {"id": "pedal", "category": "Recursos", "title": "Nota pedal",
     "summary": "Una nota grave que se repite mientras lo demás cambia.",
     "body": [
         "En el metal el pedal es la cuerda al aire repetida. Crea ancla y sensación de motor.",
         "La armonía se mueve arriba del pedal: cambian las notas que aparecen entre cada golpe al pedal.",
         "Es la base del 'chugging' y de los riffs de galope."],
     "example": "E E E b2 E E E 4 E E E b3: la E grave es el pedal.",
     "tip": "Cambia solo una nota cada 4 golpes para mantener la tensión."},
    {"id": "ritmo", "category": "Ritmo", "title": "Figuras, subdivisión y galope",
     "summary": "Cómo se divide el compás: negra, corchea, semicorchea.",
     "body": [
         "En 4/4 hay 4 negras, 8 corcheas o 16 semicorcheas por compás.",
         "Galope: corchea + 2 semicorcheas (1 y-a 2 y-a). Es el ritmo icónico de Iron Maiden y thrash.",
         "Doble pedal y blast beat usan subdivisión rápida de semicorcheas o fusas."],
     "example": "Galope: ♪ ♬ → ritmo [480, 240, 240] en ticks del analizador.",
     "tip": "Practica con metrónomo a velocidad lenta y sube 5 BPM por semana."},
    {"id": "compas", "category": "Ritmo", "title": "Compases y compás impar",
     "summary": "Cómo se agrupan los tiempos: 4/4, 3/4, 6/8, 7/8...",
     "body": [
         "El numerador dice cuántos tiempos; el denominador qué figura vale un tiempo.",
         "6/8 se siente en 2 grupos de 3; 7/8 suele ser 2+2+3 o 3+2+2.",
         "Cambios de compás en puentes o breakdowns rompen la previsibilidad del 4/4."],
     "example": "7/8 como 4/4 con la última corchea recortada.",
     "tip": "Cuenta en voz alta la agrupación (1-2-1-2-1-2-3) para internalizarla."},
    {"id": "expresion", "category": "Técnica", "title": "Bends y vibrato",
     "summary": "Expresividad: afinar entre notas.",
     "body": [
         "Bend: estirar la cuerda para subir de altura (1/2 tono, 1 tono...).",
         "Vibrato: oscilación de altura para dar vida a una nota larga.",
         "En un solo, un buen bend entona; lo malo es quedarse corto o largo."],
     "example": "Bend de 1 tono desde el traste 7 de la cuerda 3 llega a la altura del traste 9.",
     "tip": "Toca la nota destino primero y luego intenta igualarla con el bend."},
    {"id": "legato", "category": "Técnica", "title": "Legato y slides",
     "summary": "Notas ligadas sin picar cada una.",
     "body": [
         "Hammer-on: golpear con un dedo; pull-off: tirar para soltar. Slides: deslizar entre trastes.",
         "El legato da fluidez a pasajes rápidos y reduce el trabajo de la mano derecha.",
         "Se combina con pentatónicas o escalas de 3 notas por cuerda."],
     "example": "Escala de 3 notas por cuerda ligada: 5-7-8 en una cuerda, 5-7-9 en la siguiente.",
     "tip": "Mantén los dedos de la mano izquierda cerca del mástil."},
    {"id": "armonicos", "category": "Técnica", "title": "Armónicos",
     "summary": "Notas cristalinas tocando la cuerda sin pisarla del todo.",
     "body": [
         "Armónicos naturales en los trastes 5, 7 y 12 (12 = octava).",
         "Armónicos artificiales: pulgar o dedo sobre la cuerda mientras se pica.",
         "Pinch harmonics dan el chillido típico del metal."],
     "example": "Traste 12 de la cuerda 6 al aire: E una octava arriba.",
     "tip": "Coloca el dedo justo encima del alambre, no detrás."},
    {"id": "estructura", "category": "Composición", "title": "Estructura y repetición",
     "summary": "Los riffs se repiten y combinan en secciones.",
     "body": [
         "Forma típica: intro – verso – pre-estribillo – estribillo – puente – solo – estribillo – final.",
         "Un riff es un patrón de 1-8 compases que se repite; el analizador los agrupa por huella exacta.",
         "El contraste entre secciones (otro riff, otro ritmo, otro registro) es lo que mantiene el interés."],
     "example": "Verso con riff chug a 4 compases, estribillo con acordes abiertos.",
     "tip": "Cada sección nueva debe cambiar al menos una cosa: ritmo, registro o armonía."},
]

_NOTE_INDEX = {n: i for i, n in enumerate(NOTE_NAMES)}

# Ficha didáctica por escala. brightness: 1 (muy oscura) a 7 (muy brillante).
SCALE_FACTS = {
    "major": {
        "mood": "Brillante y estable", "brightness": 6, "characteristic": [],
        "key": "Es la referencia: las demás escalas se describen por lo que cambian respecto a ella.",
        "compare": "Frente a la menor natural, tiene la 3ª, la 6ª y la 7ª mayores.",
        "use": "Rock melódico, power metal, estribillos épicos.",
        "tip": "Si una melodía suena 'feliz', casi seguro es mayor."},
    "dorian": {
        "mood": "Menor, pero luminoso", "brightness": 4, "characteristic": ["6"],
        "key": "Es una menor con la 6ª mayor: menos triste, más 'abierta' y épica.",
        "compare": "Igual que la menor natural salvo la 6ª, que sube un semitono.",
        "use": "Heavy metal clásico, rock, funk.",
        "tip": "Insiste en la 6ª sobre un acorde menor: ahí está su color."},
    "phrygian": {
        "mood": "Oscuro y tenso", "brightness": 2, "characteristic": ["b2"],
        "key": "La b2 está a un solo semitono de la tónica: genera tensión inmediata.",
        "compare": "Igual que la menor natural salvo la 2ª, que baja un semitono.",
        "use": "Thrash, death y metal extremo; riffs de pedal que saltan a la b2.",
        "tip": "Toca la tónica, sube un traste y vuelve: ya estás sonando frigio."},
    "lydian": {
        "mood": "Brillante y soñador", "brightness": 7, "characteristic": ["#4"],
        "key": "La 4ª aumentada (#4) da una sensación flotante, de asombro.",
        "compare": "Igual que la mayor salvo la 4ª, que sube un semitono.",
        "use": "Rock progresivo, bandas sonoras, solos melódicos.",
        "tip": "Resalta la #4 como nota larga sobre el acorde de tónica."},
    "mixolydian": {
        "mood": "Mayor con carácter de rock", "brightness": 5, "characteristic": ["b7"],
        "key": "La b7 evita la resolución clásica: suena mayor pero rudo, de rock.",
        "compare": "Igual que la mayor salvo la 7ª, que baja un semitono.",
        "use": "Rock, blues-rock, heavy clásico.",
        "tip": "Prueba alternar el acorde de tónica con el de la bVII."},
    "minor": {
        "mood": "Triste y poderoso", "brightness": 3, "characteristic": ["b6"],
        "key": "La menor 'estándar': b3, b6 y b7 le dan el carácter oscuro y serio.",
        "compare": "Frente al dórico tiene b6; frente al frigio tiene la 2ª natural.",
        "use": "Metal en general, hard rock, baladas.",
        "tip": "Es la base de la mayoría de los riffs: domínala primero."},
    "locrian": {
        "mood": "Inestable y disonante", "brightness": 1, "characteristic": ["b2", "b5"],
        "key": "Tiene b5 sobre la tónica, por eso su acorde es disminuido y 'no encuentra casa'.",
        "compare": "Igual que el frigio pero con la 5ª bajada un semitono.",
        "use": "Breakdowns y pasajes disonantes, de uso puntual.",
        "tip": "Úsala unos compases como tensión y resuelve a otra escala."},
    "harmonic_minor": {
        "mood": "Dramática y clásica", "brightness": 3, "characteristic": ["7"],
        "key": "La 7ª natural queda a un semitono de la tónica (sensible) y deja un salto de tono y medio con la b6.",
        "compare": "Igual que la menor natural salvo la 7ª, que sube un semitono.",
        "use": "Metal neoclásico y sinfónico, solos dramáticos.",
        "tip": "Busca el salto b6 a 7: es su sello."},
    "melodic_minor": {
        "mood": "Suave y moderna", "brightness": 4, "characteristic": ["6", "7"],
        "key": "Menor con 6ª y 7ª mayores: se siente fluida, sin saltos extraños.",
        "compare": "Igual que la menor natural pero con la 6ª y la 7ª subidas.",
        "use": "Jazz y solos fluidos.",
        "tip": "Es una mayor con solo la 3ª bajada: piénsala como 'menor brillante'."},
    "phrygian_dominant": {
        "mood": "Árabe / flamenco", "brightness": 2, "characteristic": ["b2", "3"],
        "key": "La b2 junto a la 3ª mayor deja un salto de tono y medio: el sonido oriental.",
        "compare": "Igual que el frigio salvo la 3ª, que es mayor.",
        "use": "Metal neoclásico, melodías orientales, flamenco.",
        "tip": "Mira el salto b2 a 3: se oye en seguida."},
    "minor_pentatonic": {
        "mood": "Cruda y directa", "brightness": 3, "characteristic": ["b3", "b7"],
        "key": "Cinco notas sin semitonos: es muy difícil que suene mal.",
        "compare": "Es la menor natural sin la 2ª y sin la b6.",
        "use": "Blues, rock y los primeros solos de casi todos.",
        "tip": "Aprende las 5 formas en el mástil y únelas."},
    "major_pentatonic": {
        "mood": "Alegre y abierta", "brightness": 6, "characteristic": ["3", "6"],
        "key": "Cinco notas brillantes: sin 4ª ni 7ª, así no hay tensión.",
        "compare": "Es la mayor sin la 4ª ni la 7ª.",
        "use": "Country, rock sureño, solos alegres.",
        "tip": "Es la misma forma que la menor pentatónica, 3 trastes más abajo."},
    "blues": {
        "mood": "Expresiva y sucia", "brightness": 3, "characteristic": ["b5"],
        "key": "La 'blue note' (b5) entre la 4ª y la 5ª es lo que le da el sabor.",
        "compare": "Es la pentatónica menor más la b5.",
        "use": "Blues, rock y solos expresivos.",
        "tip": "No te quedes en la b5: úsala de paso entre la 4ª y la 5ª."},
}
_DEGREE_RENAME = {"lydian": {6: "#4"}}


def scale_info(root: str, scale: str) -> dict:
    if root not in _NOTE_INDEX:
        raise ValueError("Nota raíz inválida")
    if scale not in MODES:
        raise ValueError("Escala desconocida")
    label, ivs = MODES[scale]
    r = _NOTE_INDEX[root]
    steps = [b - a for a, b in zip(ivs, ivs[1:] + [12])]
    rename = _DEGREE_RENAME.get(scale, {})
    return {
        "root": root, "scale": scale, "label": label,
        "notes": [NOTE_NAMES[(r + i) % 12] for i in ivs],
        "degrees": [rename.get(i, DEGREE_NAMES[i]) for i in ivs],
        "intervals": ivs,
        "formula": " ".join({1: "S", 2: "T", 3: "T+S"}.get(s, str(s)) for s in steps),
        "steps": [{1: "S", 2: "T", 3: "T+S"}.get(s, str(s)) for s in steps],
        **SCALE_FACTS.get(scale, {}),
    }


def scale_catalog() -> list[dict]:
    return [{"id": k, "label": v[0]} for k, v in MODES.items()]
