export type MarketPrice = {
  symbol: string;
  price: number;
  change_24h: number;
  volume_24h: number;
  as_of: string;
};

export type PricesResponse = {
  source: string;
  network: string;
  prices: MarketPrice[];
};

const gatewayUrl = process.env.NEXT_PUBLIC_GATEWAY_URL ?? 'http://localhost:8080';

export async function getMarketPrices(signal?: AbortSignal): Promise<PricesResponse> {
  const response = await fetch(`${gatewayUrl}/api/v1/market/prices`, {
    signal,
    cache: 'no-store',
    headers: { Accept: 'application/json' },
  });
  if (!response.ok) throw new Error(`Market data unavailable (${response.status})`);
  return response.json() as Promise<PricesResponse>;
}
