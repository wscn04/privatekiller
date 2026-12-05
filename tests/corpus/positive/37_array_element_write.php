<?php
// EXPECT: 1
// A context array filled element by element.
function login($logger, $token): void
{
    $context = ['event' => 'login'];
    $context['value'] = $token;
    $context['source'] = 'api';
    $logger->info('login', $context);
}
