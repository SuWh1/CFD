// Altered FluidX3D source (car wind-tunnel setup); FluidX3D (c) Dr. Moritz Lehmann, non-commercial licence: https://github.com/ProjectPhysX/FluidX3D/blob/master/LICENSE.md
#include "setup.hpp"
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <map>

static std::map<string, double> read_case(const string& path) {
	std::ifstream file(path);
	if(!file) print_error("cannot open "+path);
	std::map<string, double> values;
	string key;
	double value;
	while(file>>key>>value) values[key] = value;
	return values;
}

static double need(const std::map<string, double>& values, const string& key) {
	const auto found = values.find(key);
	if(found==values.end()) print_error("case.txt has no "+key);
	return found->second;
}

void main_setup() { // car wind tunnel; required extensions in defines.hpp: FP16S, FORCE_FIELD, EQUILIBRIUM_BOUNDARIES, MOVING_BOUNDARIES, SUBGRID
	const char* folder_env = std::getenv("CFD_CASE");
	if(folder_env==nullptr) print_error("set CFD_CASE to a case folder");
	const string folder = string(folder_env)+"/";
	const std::map<string, double> c = read_case(folder+"case.txt");
	const uint Nx=(uint)need(c, "nx"), Ny=(uint)need(c, "ny"), Nz=(uint)need(c, "nz");
	const float lbm_u=(float)need(c, "lbm_u");
	units.set_m_kg_s(1.0f, lbm_u, 1.0f, (float)need(c, "h"), (float)need(c, "si_u"), (float)need(c, "si_rho"));
	LBM lbm(Nx, Ny, Nz, units.nu((float)need(c, "si_nu")));
	vector<uchar> solid(lbm.get_N());
	std::ifstream solid_file(folder+"solid.bin", std::ios::binary);
	solid_file.read((char*)solid.data(), (std::streamsize)solid.size());
	if((ulong)solid_file.gcount()!=lbm.get_N()) print_error("solid.bin does not match the grid");
	parallel_for(lbm.get_N(), [&](ulong n) { uint x=0u, y=0u, z=0u; lbm.coordinates(n, x, y, z);
		if(solid[n]) {
			lbm.flags[n] = TYPE_S|TYPE_X;
		} else if(z==0u) {
			lbm.flags[n] = TYPE_S; // the road; it starts moving after initialization, below
		} else {
			lbm.u.x[n] = lbm_u;
			if(x==0u||x==Nx-1u||y==0u||y==Ny-1u||z==Nz-1u) lbm.flags[n] = TYPE_E;
		}
	});
	const ulong steps=(ulong)need(c, "steps"), average_from=(ulong)need(c, "average_from"), every=(ulong)need(c, "average_every");
	const uint x0=(uint)need(c, "crop_x0"), y0=(uint)need(c, "crop_y0"), z0=(uint)need(c, "crop_z0");
	const ulong cx=(ulong)need(c, "crop_x1")-x0, cy=(ulong)need(c, "crop_y1")-y0, cz=(ulong)need(c, "crop_z1")-z0;
	vector<float> mean(cx*cy*cz*3ull, 0.0f);
	uint samples = 0u;
	std::ofstream forces(folder+"forces.txt");
	const ulong force_every = 5ull; // the force ripples every ~30-60 steps; sparse samples alias it into fake swings of several Cd
	ulong next_sample = average_from;
	lbm.run(0u, steps); // a road initialized as moving keeps fake momentum in its cells, read as ~9x drag on whatever rests on it
	parallel_for(lbm.get_N(), [&](ulong n) { uint x=0u, y=0u, z=0u; lbm.coordinates(n, x, y, z); if(z==0u&&!solid[n]) lbm.u.x[n] = lbm_u; });
	lbm.u.write_to_device();
	lbm.update_moving_boundaries();
	while(lbm.get_t()<steps) {
		lbm.run(min(force_every, steps-lbm.get_t()), steps);
		const float3 f = lbm.object_force(TYPE_S|TYPE_X);
		forces<<lbm.get_t()<<" "<<units.si_F(f.x)<<" "<<units.si_F(f.y)<<" "<<units.si_F(f.z)<<"\n";
		if(!std::isfinite(f.x+f.y+f.z)) { forces.close(); print_error("the flow blew up by step "+to_string(lbm.get_t())); }
		if(lbm.get_t()<next_sample) continue;
		next_sample += every;
		lbm.update_fields();
		lbm.u.read_from_device();
		parallel_for(cz, [&](ulong k) {
			for(ulong j=0ull; j<cy; j++) for(ulong i=0ull; i<cx; i++) {
				const ulong n=lbm.index(x0+(uint)i, y0+(uint)j, z0+(uint)k), m=((k*cy+j)*cx+i)*3ull;
				mean[m] += lbm.u.x[n];
				mean[m+1u] += lbm.u.y[n];
				mean[m+2u] += lbm.u.z[n];
			}
		});
		samples++;
	}
	forces.close();
	if(samples==0u) print_error("no flow samples were averaged");
	for(float& v : mean) v /= (float)samples;
	std::ofstream out(folder+"u_mean.bin", std::ios::binary);
	out.write((const char*)mean.data(), (std::streamsize)(mean.size()*sizeof(float)));
	print_info("averaged "+to_string(samples)+" samples");
}
