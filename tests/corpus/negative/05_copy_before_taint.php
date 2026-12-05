<?php
// EXPECT: 0
$a = 'ok'; $b = $a; $a = $password; $logger->info($b);
