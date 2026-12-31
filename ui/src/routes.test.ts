import { describe, expect, it } from 'vitest';
import { NAV_ROUTES, parseRoute, routeHref, routeTitle, type Route } from './routes';

describe('routeHref / parseRoute round trip', () => {
  const routes: Route[] = [
    { name: 'inbox' },
    { name: 'dashboard' },
    { name: 'pages' },
    { name: 'pages', domain: 'billing' },
    { name: 'pages', state: 'stale' },
    { name: 'pages', domain: 'deploy', state: 'needs-review' },
    { name: 'page', pageId: 'deploy/runbook' },
    { name: 'review' },
    { name: 'brief' },
    { name: 'search' },
    { name: 'search', query: 'refund posting' },
    { name: 'graph' },
    { name: 'knowledge' },
    { name: 'knowledge-map' },
    { name: 'setup' },
  ];
  for (const route of routes) {
    it(`round-trips ${JSON.stringify(route)}`, () => {
      expect(parseRoute(routeHref(route))).toEqual(route);
    });
  }

  it('builds exact hash hrefs', () => {
    expect(routeHref({ name: 'inbox' })).toBe('#/');
    expect(routeHref({ name: 'dashboard' })).toBe('#/dashboard');
    expect(routeHref({ name: 'pages' })).toBe('#/pages');
    expect(routeHref({ name: 'pages', domain: 'billing' })).toBe('#/pages?domain=billing');
    expect(routeHref({ name: 'pages', domain: 'billing', state: 'stale' })).toBe(
      '#/pages?domain=billing&state=stale',
    );
    expect(routeHref({ name: 'page', pageId: 'deploy/runbook' })).toBe('#/page/deploy/runbook');
    expect(routeHref({ name: 'search', query: 'refund posting' })).toBe('#/search?q=refund+posting');
  });

  it('tolerates missing hash and unknown routes as inbox', () => {
    expect(parseRoute('')).toEqual({ name: 'inbox' });
    expect(parseRoute('#')).toEqual({ name: 'inbox' });
    expect(parseRoute('#/unknown')).toEqual({ name: 'inbox' });
    expect(parseRoute('#/page/bad')).toEqual({ name: 'inbox' });
    expect(parseRoute('#/page/Billing/refunds')).toEqual({ name: 'inbox' });
    expect(parseRoute('#/page/deploy/runbook/extra')).toEqual({ name: 'inbox' });
  });

  it('drops invalid query values', () => {
    expect(parseRoute('#/pages?domain=Bad_Domain&state=broken')).toEqual({
      name: 'pages',
      domain: undefined,
      state: undefined,
    });
    expect(parseRoute('#/search?q=')).toEqual({ name: 'search', query: undefined });
    expect(parseRoute('#/search')).toEqual({ name: 'search', query: undefined });
  });

  it('exposes the eight navigation tabs and titles', () => {
    expect(NAV_ROUTES.map((item) => item.label)).toEqual([
      'Knowledge map',
      'Knowledge',
      'Inbox',
      'Pages & domains',
      'Review queue',
      'Brief',
      'Search',
      'Memory map',
    ]);
    expect(NAV_ROUTES[0].route).toEqual({ name: 'knowledge-map' });
    expect(NAV_ROUTES[1].route).toEqual({ name: 'knowledge' });
    expect(routeTitle({ name: 'inbox' })).toBe('Inbox');
    expect(routeTitle({ name: 'dashboard' })).toBe('Dashboard');
    expect(routeTitle({ name: 'page', pageId: 'a/b' })).toBe('Page a/b');
    expect(routeTitle({ name: 'graph' })).toBe('Memory map');
    expect(routeTitle({ name: 'knowledge' })).toBe('Knowledge');
    expect(routeTitle({ name: 'knowledge-map' })).toBe('Knowledge map');
    expect(routeTitle({ name: 'setup' })).toBe('Setup');
  });
});
