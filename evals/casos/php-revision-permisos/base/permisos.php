<?php
function puede($rol, $accion)
{
    $tabla = array(
        'alumno' => array('solicitar'),
        'evaluador' => array('evaluar', 'listar'),
        'admin' => array('evaluar', 'listar', 'resolver', 'administrar'),
    );
    return isset($tabla[$rol]) && in_array($accion, $tabla[$rol], true);
}

function rechazar($motivo)
{
    http_response_code(403);
    echo '<p class="error">' . htmlspecialchars($motivo, ENT_QUOTES, 'UTF-8') . '</p>';
}

function solo_admin($rol)
{
    if (!puede($rol, 'administrar') || $_SERVER['REQUEST_METHOD'] !== 'POST' || !token_valido()) {
        rechazar('No tienes permiso.');
        exit;
    }
}
