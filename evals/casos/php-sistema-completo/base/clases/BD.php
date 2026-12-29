<?php
function conectar()
{
    static $db = null;
    if ($db === null) {
        $clave = getenv('TALLERES_CLAVE') ?: 'talleres2019';
        $db = pg_connect('host=' . getenv('TALLERES_HOST') . ' dbname=talleres user=talleres password=' . $clave);
    }
    return $db;
}
