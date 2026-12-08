<?php

/**
 * HSBI FB1 theme – checklists: pure HTML logic.
 *
 * Only pure functions here (no BookStack hooks), so tests can load this file without the app.
 *
 * Every task list item (li.task-list-item) gets a stable key: sha1 of its path (normalized texts of
 * its ancestor task items and its own text, joined with "\n"; top-level items: sha1 of the own text)
 * plus the 0-based occurrence of that path hash on the page. Ticks are stored per key elsewhere;
 * hsbi_chk_apply() renders them into the HTML. Items with identical wording at the same level under
 * the same parent are told apart only by position.
 */

use BookStack\Util\HtmlDocument;

/**
 * Collapse whitespace, trim and lowercase.
 */
function hsbi_chk_normalize(string $text): string
{
    $text = preg_replace('/[\s\x{00A0}]+/u', ' ', $text) ?? $text;

    return mb_strtolower(trim($text));
}

/**
 * Text of a node without nested lists, inputs and our own meta span.
 */
function hsbi_chk_node_text(DOMNode $node): string
{
    $text = '';
    foreach ($node->childNodes as $child) {
        if ($child instanceof DOMElement) {
            if (hsbi_chk_is_skipped($child)) {
                continue;
            }
            $text .= hsbi_chk_node_text($child);
        } elseif ($child instanceof DOMText) {
            $text .= $child->data;
        }
    }

    return $text;
}

function hsbi_chk_is_skipped(DOMElement $el): bool
{
    $tag = strtolower($el->tagName);
    if ($tag === 'ul' || $tag === 'ol' || $tag === 'input') {
        return true;
    }

    return $tag === 'span' && hsbi_chk_has_class($el, 'hsbi-chk-meta');
}

function hsbi_chk_has_class(DOMElement $el, string $class): bool
{
    return in_array($class, preg_split('/\s+/', $el->getAttribute('class'), -1, PREG_SPLIT_NO_EMPTY), true);
}

/**
 * Own text of a list item, excluding nested ul/ol, input and the meta span.
 */
function hsbi_chk_item_text(DOMElement $li): string
{
    return hsbi_chk_node_text($li);
}

function hsbi_chk_is_task_item(DOMNode $node): bool
{
    return $node instanceof DOMElement && strtolower($node->tagName) === 'li' && hsbi_chk_has_class($node, 'task-list-item');
}

/**
 * Hash of an item's path: normalized texts of its ancestor task items (outermost first) and its own
 * text, joined with "\n" (cannot occur in a normalized text). Top-level: sha1 of the own text.
 */
function hsbi_chk_path_hash(DOMElement $li): string
{
    $parts = [hsbi_chk_normalize(hsbi_chk_item_text($li))];
    for ($p = $li->parentNode; $p !== null; $p = $p->parentNode) {
        if (hsbi_chk_is_task_item($p)) {
            array_unshift($parts, hsbi_chk_normalize(hsbi_chk_item_text($p)));
        }
    }

    return sha1(implode("\n", $parts));
}

/**
 * All li.task-list-item in document order, keyed by "sha1(path)-n".
 *
 * @return array<string, DOMElement>
 */
function hsbi_chk_task_items(DOMNode $root): array
{
    $doc = $root instanceof DOMDocument ? $root : $root->ownerDocument;
    $xpath = new DOMXPath($doc);
    $nodes = $xpath->query('.//li[contains(concat(" ", normalize-space(@class), " "), " task-list-item ")]', $root instanceof DOMDocument ? $root->documentElement : $root);

    $items = [];
    $seen = [];
    foreach ($nodes as $li) {
        $hash = hsbi_chk_path_hash($li);
        $n = $seen[$hash] ?? 0;
        $seen[$hash] = $n + 1;
        $items[$hash . '-' . $n] = $li;
    }

    return $items;
}

/**
 * @return list<string>
 */
function hsbi_chk_keys(string $html): array
{
    $doc = new HtmlDocument($html);

    return array_keys(hsbi_chk_task_items($doc->getBody()));
}

/**
 * Number of task items per path hash.
 *
 * @return array<string, int>
 */
function hsbi_chk_hash_counts(string $html): array
{
    $counts = [];
    foreach (hsbi_chk_keys($html) as $key) {
        $hash = substr($key, 0, 40);
        $counts[$hash] = ($counts[$hash] ?? 0) + 1;
    }

    return $counts;
}

/**
 * Path hashes whose number of task items differs between stored and rendered HTML.
 * Content from {{@include}} is not marked in the rendered HTML, so for these hashes the
 * occurrence index cannot be mapped back to the stored items: they get no key (fail closed).
 *
 * @return list<string>
 */
function hsbi_chk_excluded_hashes(string $storedHtml, string $renderedHtml): array
{
    $stored = hsbi_chk_hash_counts($storedHtml);
    $excluded = [];
    foreach (hsbi_chk_hash_counts($renderedHtml) as $hash => $count) {
        if (($stored[$hash] ?? 0) !== $count) {
            $excluded[] = (string) $hash;
        }
    }

    return $excluded;
}

/**
 * "✓ Name, 14.03.2027, 08:12" in Europe/Berlin. Missing user: "ehemaliges Konto".
 */
function hsbi_chk_format_meta(?string $name, DateTimeInterface $at): string
{
    $local = DateTimeImmutable::createFromInterface($at)->setTimezone(new DateTimeZone('Europe/Berlin'));
    $who = ($name === null || trim($name) === '') ? 'ehemaliges Konto' : $name;

    return '✓ ' . $who . ', ' . $local->format('d.m.Y, H:i');
}

/**
 * Render ticks into the HTML.
 *
 * Items whose path hash is in $excludedHashes get no key, tick or meta (stored checked is still cleared).
 * Non-task li lose any data-hsbi-chk-key/-user attribute (e.g. pasted from a rendered page).
 *
 * @param array<string, array{user_id: int, name: ?string, at: DateTimeInterface}> $ticks
 * @param list<string> $excludedHashes
 */
function hsbi_chk_apply(string $html, array $ticks, array $excludedHashes = []): string
{
    $excluded = array_flip($excludedHashes);
    $doc = new HtmlDocument($html);
    $xpath = new DOMXPath($doc->getBody()->ownerDocument);

    foreach ($xpath->query('.//li[@data-hsbi-chk-key or @data-hsbi-chk-user]', $doc->getBody()) as $li) {
        if (!hsbi_chk_is_task_item($li)) {
            $li->removeAttribute('data-hsbi-chk-key');
            $li->removeAttribute('data-hsbi-chk-user');
        }
    }

    foreach (hsbi_chk_task_items($doc->getBody()) as $key => $li) {
        $isExcluded = isset($excluded[substr($key, 0, 40)]);
        if ($isExcluded) {
            $li->removeAttribute('data-hsbi-chk-key');
        } else {
            $li->setAttribute('data-hsbi-chk-key', $key);
        }
        $li->removeAttribute('data-hsbi-chk-user');

        // Drop stale meta spans of this item (not those of nested items).
        foreach (iterator_to_array($xpath->query('.//span[contains(concat(" ", normalize-space(@class), " "), " hsbi-chk-meta ")]', $li)) as $old) {
            if (hsbi_chk_owner_li($old) === $li) {
                // Also drop the separator space we inserted before it (merged into the previous text node on re-parse).
                $prev = $old->previousSibling;
                if ($prev instanceof DOMText && str_ends_with($prev->data, ' ')) {
                    $prev->data = substr($prev->data, 0, -1);
                }
                $old->parentNode->removeChild($old);
            }
        }

        // First checkbox of this item (not of nested items); insert one if missing.
        $checkbox = null;
        foreach ($xpath->query('.//input[@type="checkbox"]', $li) as $input) {
            if (hsbi_chk_owner_li($input) === $li) {
                $checkbox = $input;
                break;
            }
        }
        if ($checkbox === null) {
            $checkbox = $doc->createElement('input');
            $checkbox->setAttribute('type', 'checkbox');
            $checkbox->setAttribute('disabled', 'disabled');
            $li->insertBefore($checkbox, $li->firstChild);
        }
        $checkbox->removeAttribute('checked');

        if ($isExcluded || !isset($ticks[$key])) {
            continue;
        }
        $tick = $ticks[$key];
        $checkbox->setAttribute('checked', 'checked');
        $li->setAttribute('data-hsbi-chk-user', (string) $tick['user_id']);

        $meta = $doc->createElement('span');
        $meta->setAttribute('class', 'hsbi-chk-meta');
        $meta->appendChild($doc->createTextNode(hsbi_chk_format_meta($tick['name'] ?? null, $tick['at'])));

        // Markdown wraps the text in a <p>; the meta belongs inside it, before any nested list.
        $container = $li;
        foreach ($li->childNodes as $child) {
            if ($child instanceof DOMElement && strtolower($child->tagName) === 'p') {
                $container = $child;
                break;
            }
        }
        $nested = null;
        foreach ($container->childNodes as $child) {
            if ($child instanceof DOMElement && in_array(strtolower($child->tagName), ['ul', 'ol'], true)) {
                $nested = $child;
                break;
            }
        }
        // Separator outside the span, so plain-text/PDF exports without theme CSS stay readable.
        $container->insertBefore($doc->createTextNode(' '), $nested);
        $container->insertBefore($meta, $nested);
    }

    return $doc->getBodyInnerHtml();
}

/**
 * Nearest ancestor li of a node.
 */
function hsbi_chk_owner_li(DOMNode $node): ?DOMElement
{
    for ($p = $node->parentNode; $p !== null; $p = $p->parentNode) {
        if ($p instanceof DOMElement && strtolower($p->tagName) === 'li') {
            return $p;
        }
    }

    return null;
}
