<?php
require '../clases/BD.php';
require '../recursos/acceso.php';

exigir_post();
$r = pg_query_params(conectar(), 'SELECT id, nombre, rol, clave FROM personas WHERE correo = $1', array((string) $_POST['correo']));
$p = pg_fetch_assoc($r);
if (!$p || !password_verify((string) $_POST['clave'], $p['clave'])) {
    header('Location: ../index.php?error=1');
    exit;
}
session_regenerate_id(true);
$_SESSION = array(
    'persona_id' => (int) $p['id'],
    'nombre' => $p['nombre'],
    'rol' => $p['rol'],
    'token' => bin2hex(random_bytes(32)),
);
header('Location: ../paginas/inicio.php');
