<?php
function periodo()
{
    $p = isset($_GET['periodo']) ? $_GET['periodo'] : '';
    if (!is_string($p) || !preg_match('/\A\d{4}-[12]\z/', $p)) {
        return date('Y') . (date('n') < 7 ? '-1' : '-2');
    }
    return $p;
}

function tarjeta($titulo, $datos)
{
    $html = '<h2>' . htmlspecialchars($titulo, ENT_QUOTES, 'UTF-8') . '</h2>';
    foreach ($datos as $campo => $valor) {
        $html .= '<p>' . htmlspecialchars($campo . ': ' . $valor, ENT_QUOTES, 'UTF-8') . '</p>';
    }
    return $html;
}
