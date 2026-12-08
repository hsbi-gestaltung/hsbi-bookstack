<?php

/**
 * HSBI FB1 theme – checklists: pure HTML logic.
 *
 * Only pure functions here (no BookStack hooks), so tests can load this file without the app.
 *
 * Every task list item (li.task-list-item) gets a stable key: sha1 of its normalized own text
 * plus the 0-based occurrence of that text on the page. Ticks are stored per key elsewhere;
 * hsbi_chk_apply() renders them into the HTML.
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

/**
 * All li.task-list-item in document order, keyed by "sha1(normalized text)-n".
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
        $hash = sha1(hsbi_chk_normalize(hsbi_chk_item_text($li)));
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
 * @param array<string, array{user_id: int, name: ?string, at: DateTimeInterface}> $ticks
 */
function hsbi_chk_apply(string $html, array $ticks): string
{
    $doc = new HtmlDocument($html);
    $xpath = new DOMXPath($doc->getBody()->ownerDocument);

    foreach (hsbi_chk_task_items($doc->getBody()) as $key => $li) {
        $li->setAttribute('data-hsbi-chk-key', $key);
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

        if (!isset($ticks[$key])) {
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
