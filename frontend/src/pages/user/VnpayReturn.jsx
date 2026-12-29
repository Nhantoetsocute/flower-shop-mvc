import { useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { AlertTriangle, CheckCircle2, LoaderCircle, ShoppingBag } from 'lucide-react'
import { api, errorMessage } from '../../services/api'

const money = value => new Intl.NumberFormat('vi-VN').format(Number(value || 0)) + ' ₫'

export default function VnpayReturn() {
  const location = useLocation(), [result, setResult] = useState(null), [error, setError] = useState('')
  useEffect(() => {
    let active = true
    api.get(`/api/don-hang/vnpay/xac-thuc-ket-qua${location.search}`).then(({ data }) => { if (active) setResult(data) }).catch(err => { if (active) setError(errorMessage(err)) })
    return () => { active = false }
  }, [location.search])
  const order = result?.donHang
  return <main className="vnpay-return-screen"><section className="vnpay-return-card">
    {!result && !error ? <div className="vnpay-return-wait"><LoaderCircle className="animate-spin" size={30}/><p>Đang xác thực kết quả thanh toán...</p></div> : error ? <><div className="vnpay-return-icon failed"><AlertTriangle size={34}/></div><h1>Không thể xác thực giao dịch</h1><p className="vnpay-return-message">{error}</p><Link to="/my-orders" className="vnpay-return-primary">Xem đơn hàng của tôi</Link></> : result.thanhCong ? <><div className="vnpay-return-icon success"><CheckCircle2 size={36}/></div><span className="vnpay-return-kicker">VNPAY SANDBOX</span><h1>Thanh toán VNPAY thành công!</h1><p className="vnpay-return-message">Đơn hàng của bạn đã được ghi nhận thanh toán.</p><div className="vnpay-receipt"><div><span>Mã đơn hàng</span><b>{order?.maDonHang}</b></div><div><span>Mã giao dịch VNPAY</span><b>{order?.maGiaoDichVnpay || '—'}</b></div><div><span>Ngân hàng</span><b>{order?.nganHangVnpay || '—'}</b></div><div><span>Tổng tiền đã thanh toán</span><b>{money(order?.tongTien)}</b></div></div><div className="vnpay-return-buttons"><Link to="/my-orders" className="vnpay-return-primary"><ShoppingBag size={16}/> Xem đơn hàng của tôi</Link><Link to="/shop" className="vnpay-return-secondary">Tiếp tục mua sắm</Link></div></> : <><div className="vnpay-return-icon failed"><AlertTriangle size={34}/></div><span className="vnpay-return-kicker">VNPAY SANDBOX</span><h1>Thanh toán không thành công</h1><p className="vnpay-return-message">{result.thongBao || 'Giao dịch đã bị hủy hoặc thất bại.'} Đơn hàng đã được hủy và tồn kho hoàn lại.</p><Link to="/shop" className="vnpay-return-primary">Quay lại cửa hàng</Link></>}
  </section></main>
}
