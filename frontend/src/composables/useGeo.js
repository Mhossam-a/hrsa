import { reactive } from "vue"

export function haversine(lat1, lon1, lat2, lon2) {
	const R = 6371000
	const rad = (d) => (d * Math.PI) / 180
	const dp = rad(lat2 - lat1), dl = rad(lon2 - lon1)
	const a = Math.sin(dp / 2) ** 2 + Math.cos(rad(lat1)) * Math.cos(rad(lat2)) * Math.sin(dl / 2) ** 2
	return 2 * R * Math.asin(Math.sqrt(a))
}

/** status: idle | locating | ok | denied | unavailable | timeout */
export function useGeo() {
	const geo = reactive({ status: "idle", lat: null, lon: null, accuracy: null })

	function locate() {
		if (!navigator.geolocation) { geo.status = "unavailable"; return Promise.resolve(geo) }
		geo.status = "locating"
		return new Promise((resolve) => {
			navigator.geolocation.getCurrentPosition(
				(p) => {
					geo.lat = p.coords.latitude
					geo.lon = p.coords.longitude
					geo.accuracy = Math.round(p.coords.accuracy)
					geo.status = "ok"
					resolve(geo)
				},
				(err) => {
					geo.status = err.code === 1 ? "denied" : err.code === 3 ? "timeout" : "unavailable"
					resolve(geo)
				},
				{ enableHighAccuracy: true, timeout: 12000, maximumAge: 15000 },
			)
		})
	}
	return { geo, locate }
}
