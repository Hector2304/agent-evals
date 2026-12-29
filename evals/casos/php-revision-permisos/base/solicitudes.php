<?php
function es_propia($db, $solicitud, $usuario)
{
    $r = pg_query_params($db, 'SELECT 1 FROM solicitudes WHERE id = $1 AND alumno_id = $2', array($solicitud, $usuario));
    return pg_num_rows($r) === 1;
}

// Cada evaluador trabaja solo con las solicitudes que le asignó la coordinación.
function esta_asignada($db, $solicitud, $evaluador)
{
    $r = pg_query_params($db, 'SELECT 1 FROM asignaciones WHERE solicitud_id = $1 AND evaluador_id = $2', array($solicitud, $evaluador));
    return pg_num_rows($r) === 1;
}

function abrir_solicitud($db, $solicitud, $usuario, $rol)
{
    $ve = $rol === 'admin' || es_propia($db, $solicitud, $usuario)
        || ($rol === 'evaluador' && esta_asignada($db, $solicitud, $usuario));
    if (!$ve) {
        rechazar('No tienes acceso a esta solicitud.');
        exit;
    }
    $r = pg_query_params($db, 'SELECT id, alumno_id, motivo, ingreso, puntaje, estado FROM solicitudes WHERE id = $1', array($solicitud));
    return pg_fetch_assoc($r);
}
