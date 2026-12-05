<?php
// EXPECT: 1
// A superglobal holds the raw request.
function store($logger): void
{
    $logger->debug('post', $_POST);
}
