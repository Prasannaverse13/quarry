// Every Bittensor and Polkadot wallet extension announces itself in window.injectedWeb3
// and signs the same way, so no wallet needs its own code here.
import { api } from './ui.jsx';

const NAMES = { talisman: 'Talisman', 'subwallet-js': 'SubWallet', 'polkadot-js': 'Polkadot.js', 'bittensor-wallet': 'Bittensor Wallet', 'wallet.tao.app': 'TAO.app' };
export const GET = [['Talisman', 'https://talisman.xyz'], ['SubWallet', 'https://www.subwallet.app']];

export const wallets = () => Object.entries(window.injectedWeb3 || {}).filter(([, w]) => w?.enable || w?.connect).map(([id]) => ({ id, name: NAMES[id] || id }));

export async function open(id) {
  const w = window.injectedWeb3[id], ext = await (w.enable ? w.enable('Quarry') : w.connect('Quarry'));
  const all = await ext.accounts.get(true);
  return { ext, accounts: all.filter(a => !a.address.startsWith('0x') && (!a.type || a.type === 'sr25519')) };
}

export async function signIn(ext, address) {
  if (!ext.signer?.signRaw) throw new Error('This wallet cannot sign messages. Try another one.');
  const { nonce, message } = await (await api('/api/auth/challenge', { address })).json();
  const data = '0x' + [...new TextEncoder().encode(`<Bytes>${message}</Bytes>`)].map(b => b.toString(16).padStart(2, '0')).join('');
  const { signature } = await ext.signer.signRaw({ address, data, type: 'bytes' });
  return (await (await api('/api/auth/login', { nonce, signature })).json()).address;
}
