<?php
require 'sesion.php';

if (!hash_equals($_SESSION['token'], isset($_POST['token']) ? (string) $_POST['token'] : '')) {
    http_response_code(403);
    exit;
}

$archivo = $_FILES['comprobante'];
$permitidos = array('application/pdf', 'image/png', 'image/jpeg');

if ($archivo['size'] > 2000000 || !in_array($archivo['type'], $permitidos, true)) {
    exit('Archivo no permitido');
}

$nombre = $alumno . '_' . basename($archivo['name']);
move_uploaded_file($archivo['tmp_name'], __DIR__ . '/comprobantes/' . $nombre);
echo 'Recibido';
