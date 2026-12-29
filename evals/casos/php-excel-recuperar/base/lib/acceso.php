<?php
// Las páginas del organizador empiezan con: require __DIR__ . '/../lib/acceso.php';
session_start();
if (empty($_SESSION['organizador'])) {
    header('Location: entrar.php');
    exit;
}
