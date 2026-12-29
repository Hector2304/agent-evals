<?php
function e($texto)
{
    return htmlspecialchars((string) $texto, ENT_QUOTES, 'UTF-8');
}

function fila($valores)
{
    return '<tr><td>' . implode('</td><td>', array_map('e', $valores)) . '</td></tr>';
}

function campo_token()
{
    return '<input type="hidden" name="token" value="' . e($_SESSION['token']) . '">';
}
