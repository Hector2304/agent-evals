<?php
// Todas las páginas lo incluyen primero.
session_start();
if (!isset($_SESSION['usuario_id'])) {
    header('Location: entrar.php');
    exit;
}
$usuario = (int) $_SESSION['usuario_id'];
$rol = (string) $_SESSION['rol'];

// Las páginas que se abren con GET solo leen, así que el token se pide en los POST.
function token_valido()
{
    if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
        return true;
    }
    return hash_equals($_SESSION['token'], isset($_POST['token']) ? (string) $_POST['token'] : '');
}
