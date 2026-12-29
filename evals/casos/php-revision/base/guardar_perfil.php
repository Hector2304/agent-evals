<?php
require 'sesion.php';
require 'conexion.php';

if (!hash_equals($_SESSION['token'], isset($_POST['token']) ? (string) $_POST['token'] : '')) {
    http_response_code(403);
    exit;
}

// Cada quien edita su cuenta. La página personal se guarda como la escribe el alumno.
pg_query_params(
    $db,
    'UPDATE alumnos SET nombre = $1, sitio = $2 WHERE id = $3',
    array((string) $_POST['nombre'], (string) $_POST['sitio'], $alumno)
);
header('Location: mis_reservas.php');
