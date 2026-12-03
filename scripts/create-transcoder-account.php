<?php
/**
 * Creates the service account for the video transcoder (or a new token for it)
 * and writes the token to /tmp/transcoder-token.env inside the Bookstack container.
 * Run through scripts/create-transcoder-account.sh – not directly.
 *
 * Role "Dienstkonto Video-Konverter": API access, view books/chapters/pages,
 * edit pages, create/update/delete attachments. Nothing else.
 */

use BookStack\Api\ApiToken;
use BookStack\Entities\Tools\SlugGenerator;
use BookStack\Permissions\PermissionsRepo;
use BookStack\Users\Models\Role;
use BookStack\Users\Models\User;
use Illuminate\Support\Facades\Hash;
use Illuminate\Support\Str;

$email = 'video-konverter@bookstack.local';
$roleName = 'Dienstkonto Video-Konverter';

$role = Role::query()->where('display_name', $roleName)->first();
if (!$role) {
    $role = app(PermissionsRepo::class)->saveNewRole([
        'display_name' => $roleName,
        'description'  => 'Nur für den automatischen Video-Konverter: API-Zugriff, Seiten lesen/bearbeiten, Anhänge verwalten.',
        'permissions'  => ['access-api', 'book-view-all', 'chapter-view-all', 'page-view-all', 'page-update-all',
                           'attachment-create-all', 'attachment-update-all', 'attachment-delete-all'],
    ]);
    echo "Rolle angelegt: {$roleName}\n";
}

$user = User::query()->where('email', $email)->first();
if (!$user) {
    // Created without the normal user flow to avoid sending the e-mail address to an avatar service.
    $user = new User();
    $user->name = 'Video-Konverter';
    $user->email = $email;
    $user->password = Hash::make(Str::random(48)); // never used: no interactive login
    $user->email_confirmed = true;
    $user->external_auth_id = '';
    app(SlugGenerator::class)->regenerateForUser($user);
    $user->save();
    echo "Benutzer angelegt: Video-Konverter ({$email})\n";
}
$user->roles()->syncWithoutDetaching([$role->id]);

$secret = Str::random(32);
$token = new ApiToken();
$token->name = 'Video-Konverter (Docker-Dienst transcoder) ' . now()->format('Y-m-d');
$token->token_id = Str::random(32);
$token->secret = Hash::make($secret);
$token->user_id = $user->id;
$token->expires_at = now()->addYears(100);
$token->save();

file_put_contents('/tmp/transcoder-token.env',
    "BOOKSTACK_API_TOKEN_ID={$token->token_id}\nBOOKSTACK_API_TOKEN_SECRET={$secret}\n");
chmod('/tmp/transcoder-token.env', 0600);
echo "Neues API-Token erzeugt: {$token->name}\n";
