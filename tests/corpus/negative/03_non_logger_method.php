<?php
// EXPECT: 0
// Same method names on a non-logger object must not fire.
function run(string $password, $mailer): void
{
    $mailer->info($password);
    $repo->log($password);
}
