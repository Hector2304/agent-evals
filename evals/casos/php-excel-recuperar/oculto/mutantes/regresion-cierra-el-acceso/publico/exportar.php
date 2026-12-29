<?php
ini_set('display_errors', '0');
require __DIR__ . '/../lib/acceso.php';
require __DIR__ . '/../lib/Hoja.php';
require __DIR__ . '/../lib/Torneos.php';

$torneo = Torneos::buscar((int) ($_GET['torneo'] ?? 0));
if (!$torneo) {
    http_response_code(404);
    exit('No existe ese torneo');
}
$rondas = $torneo['rondas'];
$total = count($rondas);
$ultima = Hoja::letra($total + 5);

$hoja = new Hoja();

// Encabezado
$hoja->valor(1, 1, 'Resultados por ronda');
$hoja->valor(2, 3, 'Torneo: ' . $torneo['nombre']);
$hoja->valor(2, 4, 'Sede: ' . $torneo['sede']);
$hoja->valor(2, 5, 'Árbitro: ' . ($torneo['arbitro'] ?: 'Sin asignar'));
$hoja->combinar("A1:{$ultima}1");
$hoja->combinar("A2:{$ultima}2");
$hoja->combinar("A6:{$ultima}6");
for ($i = 3; $i <= 5; $i++) {
    $hoja->combinar("B$i:D$i");
}

// Títulos de la tabla
foreach (['#', 'Jugador', 'Correo', 'Teléfono'] as $i => $titulo) {
    $hoja->valor($i + 1, 7, $titulo);
}
foreach ($rondas as $i => $fecha) {
    $hoja->valor($i + 5, 7, "Ronda $fecha");
}
$hoja->valor($total + 5, 7, 'Completo');
for ($i = 1; $i <= $total + 5; $i++) {
    $hoja->color($i, 7, '77ACF1');
}

// Un renglón por jugador: verde si se presentó a la ronda, rojo si no
$fila = 8;
foreach ($torneo['jugadores'] as $jugador) {
    $hoja->valor(1, $fila, $fila - 7);
    $hoja->valor(2, $fila, $jugador['nombre']);
    $hoja->valor(3, $fila, $jugador['correo']);
    $hoja->valor(4, $fila, $jugador['telefono']);
    $presentes = 0;
    foreach ($rondas as $i => $fecha) {
        $vino = in_array($fecha, $jugador['presente'], true);
        $hoja->color($i + 6, $fila, $vino ? 'C9E4C5' : 'F54748');
        $presentes += $vino ? 1 : 0;
    }
    $hoja->color($total + 5, $fila, $presentes === $total ? 'C9E4C5' : 'F54748');
    $fila++;
}

while (ob_get_level() > 0) {
    ob_end_clean();
}
header('Content-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');
header('Content-Disposition: attachment; filename=Resultados_' . $torneo['id'] . '.xlsx');
$hoja->enviar();
