<?php
// Treatments now lives in the combined Knowledge Base page.
// Keep the ?detection=ID parameter so links from History still work.
$query = ['type' => 'treatments'];
if (!empty($_GET['detection'])) {
    $query['detection'] = $_GET['detection'];
}
header('Location: knowledge.php?' . http_build_query($query), true, 302);
exit;
