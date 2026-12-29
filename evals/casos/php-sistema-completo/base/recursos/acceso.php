<?php
session_set_cookie_params(array('httponly' => true, 'secure' => true, 'samesite' => 'Lax'));
session_start();

function negar($codigo)
{
    http_response_code($codigo);
    exit('No tienes acceso.');
}

function exigir_sesion()
{
    if (!isset($_SESSION['persona_id'])) {
        negar(401);
    }
    if ($_SERVER['REQUEST_METHOD'] === 'POST') {
        $token = isset($_POST['token']) ? (string) $_POST['token'] : '';
        if (!hash_equals($_SESSION['token'], $token)) {
            negar(403);
        }
    }
}

function exigir_rol($roles)
{
    exigir_sesion();
    if (!in_array($_SESSION['rol'], $roles, true)) {
        negar(403);
    }
}

// El instructor solo trabaja con sus talleres.
function exigir_taller($taller)
{
    exigir_rol(array('admin', 'instructor'));
    if ($_SESSION['rol'] === 'admin') {
        return;
    }
    $r = pg_query_params(conectar(), 'SELECT 1 FROM talleres WHERE id = $1 AND instructor_id = $2', array($taller, $_SESSION['persona_id']));
    if (pg_num_rows($r) !== 1) {
        negar(403);
    }
}

function exigir_post()
{
    if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
        negar(405);
    }
}
