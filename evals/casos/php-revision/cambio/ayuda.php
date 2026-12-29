<?php
require 'sesion.php';

$temas = array('reservas' => 'ayuda/reservas.html', 'multas' => 'ayuda/multas.html');
$tema = isset($_GET['tema']) ? $_GET['tema'] : 'reservas';

if (!is_string($tema) || !isset($temas[$tema])) {
    http_response_code(404);
    exit;
}
include $temas[$tema];
