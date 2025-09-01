from okada_wrapper import dc3d0wrapper, dc3dwrapper
from numpy import linspace, zeros, log
from math import sin, cos, tan, radians
from matplotlib.pyplot import contourf, contour, xlabel, ylabel, title, colorbar, show, savefig
from mpl_toolkits.axes_grid1 import ImageGrid
import numpy as np
import matplotlib.pyplot as plt
import time
from matplotlib.colors import LinearSegmentedColormap
import matplotlib.ticker as mticker


def get_look_vectors():
    asc_inc = 34  # incidence of ascending track (degrees from horizontal)
    asc_pnt = -260  # pointing direction of ascending track (degrees counter-clockwise from north)
    dsc_inc = 34  # incidence of descending track (degrees from horizontal)
    dsc_pnt = -100  # pointing direction of descending track (degrees counter-clockwise from north)

    # calculate the line-of-sight vectors for each viewing geometry
    p_vec_asc = [
        sin(radians(asc_pnt)) * sin(radians(asc_inc)),
        -cos(radians(asc_pnt)) * sin(radians(asc_inc)),
        -cos(radians(asc_inc)),
    ]
    p_vec_dsc = [
        sin(radians(dsc_pnt)) * sin(radians(dsc_inc)),
        -cos(radians(dsc_pnt)) * sin(radians(dsc_inc)),
        -cos(radians(dsc_inc)),
    ]
    return p_vec_asc, p_vec_dsc


def create_okada(strike, dip, p_vec_asc, p_vec_dsc):
    # fault parameters
    rake = -1
    slip = 2
    as_length = 15000  # along-strike length
    dd_width = 10000  # down-dip width
    cd_depth = 6000  # centroid depth
    xs = 0  # x cooordinate of center of up-dip projection of the fault
    ys = 0  # y coordinate of same

    # elastic parameters
    lmda = 30e9  # 30 GPa is a standard value for continental crust
    mu = 30e9  # 30 GPa is also a standard value for continental crist
    alpha = (lmda + mu) / (lmda + 2 * mu)  # elastic constant used by Okada

    # calculate the centroid coordinates
    rc = cd_depth / tan(radians(dip))  # radial surface distance from (xs,ys) to centroid
    rcx = rc * sin(radians(strike + 90))  # coordinate shift in x from xs to centroid
    rcy = rc * cos(radians(strike + 90))  # coordinate shift in y from ys to centroid
    xc = xs + rcx  # x coordinate of centroid
    yc = ys + rcy  # y coordinate of centroid

    # make a rotation matrix to account for strike
    R = np.array(
        [
            [cos(radians(strike - 90)), -sin(radians(strike - 90))],
            [sin(radians(strike - 90)), cos(radians(strike - 90))],
        ]
    )

    # convert slip and rake to strike-slip and dip-slip
    ss = slip * cos(radians(rake))
    ds = slip * sin(radians(rake))

    # set up a grid for computation
    n = (101, 101)
    x = linspace(-25000, 25000, n[0])  # these are the plot bounds
    y = linspace(-25000, 25000, n[1])

    UX = zeros((n[0], n[1]))  # and these three arrays contain the output
    UY = zeros((n[0], n[1]))
    UZ = zeros((n[0], n[1]))

    # loop through the points on your grid
    for i in range(n[0]):
        for j in range(n[1]):
            # shift and rotate the coordinates into Okada geometry
            P = np.array([[x[i] - xc], [y[j] - yc]])  # observation point wrt centroid in map coordinates
            Q = R.dot(P)  # observation point rotated into Okada geometry

            # run the Okada dc3d function on the rotated coordinates
            success, u, grad_u = dc3dwrapper(
                alpha,
                [Q[0], Q[1], 0],
                cd_depth,
                dip,
                [-as_length / 2, as_length / 2],
                [-dd_width / 2, dd_width / 2],
                [ss, ds, 0.0],
            )
            assert success == 0

            # here u[0] is strike-parallel displacement and u[1] is strike-normal displacement
            UX[i, j] = u[0] * sin(radians(strike)) - u[1] * cos(radians(strike))  # x displacement
            UY[i, j] = u[0] * cos(radians(strike)) - u[1] * sin(radians(strike))  # y displacement
            UZ[i, j] = u[2]  # z displacement

    # let's scale the three displacement components we calculated by these pointing vector components
    ULOS_ASC_X = np.multiply(UX, p_vec_asc[0])
    ULOS_ASC_Y = np.multiply(UY, p_vec_asc[1])
    ULOS_ASC_Z = np.multiply(UZ, p_vec_asc[2])

    ULOS_DSC_X = np.multiply(UX, p_vec_dsc[0])
    ULOS_DSC_Y = np.multiply(UY, p_vec_dsc[1])
    ULOS_DSC_Z = np.multiply(UZ, p_vec_dsc[2])

    # sum them to get the predicted line-of-sight displacement for each viewing geometry
    ULOS_ASC = ULOS_ASC_X + ULOS_ASC_Y + ULOS_ASC_Z
    ULOS_DSC = ULOS_DSC_X + ULOS_DSC_Y + ULOS_DSC_Z
    return ULOS_ASC.T, ULOS_DSC.T


def create_mogi(size, delta_V, p_vec_asc, p_vec_dsc):
    # Define Mogi source parameters
    # delta_V = 100.0  # Volume change (cubic meters)
    depth = 5.0  # Depth of the source (meters)
    nu = 0.25  # Poisson's ratio

    # Create a grid of (x, y) coordinates
    x = np.linspace(-10, 10, size)  # Adjust the range and resolution as needed
    y = np.linspace(-10, 10, size)
    X, Y = np.meshgrid(x, y)

    # Calculate surface displacements for each point in the grid
    mogi = (delta_V / (np.pi * (1 - nu))) * (depth / (X**2 + Y**2 + depth**2) ** (3 / 2))
    asc_mogi = mogi * p_vec_asc[2]
    dsc_mogi = mogi * p_vec_dsc[2]
    return asc_mogi, dsc_mogi


def plot_base_okada(okada_asc, okada_dsc):
    base_cmap = LinearSegmentedColormap.from_list('custom diverging', ['#FF0000', '#FFFFFF', '#0000FF'], N=256)
    f, (ax1, ax2) = plt.subplots(1, 2, figsize=(6, 2.5))
    asc_base = ax1.imshow(okada_asc, cmap=base_cmap, vmin=-0.2, vmax=0.2)
    ax1.set(title='Ascending LOS', xticks=[], yticks=[])
    dsc_base = ax2.imshow(okada_dsc, cmap=base_cmap, vmin=-0.2, vmax=0.2)
    ax2.set(title='Descending LOS', xticks=[], yticks=[])
    f.colorbar(asc_base, ax=ax1, shrink=0.6, ticks=[-0.2, 0.2], format=mticker.FixedFormatter(['towards', 'away']))
    f.colorbar(dsc_base, ax=ax2, shrink=0.6, ticks=[-0.2, 0.2], format=mticker.FixedFormatter(['towards', 'away']))
    f.patch.set_alpha(0.0)
    plt.tight_layout()
    plt.savefig('base_okada.svg', dpi=300)


def plot_new_okada(okada_asc, okada_dsc):
    asc_cmap = LinearSegmentedColormap.from_list('custom diverging', ['#3A71E9', '#FFFFFF', '#C58E16'], N=256)
    dsc_cmap = LinearSegmentedColormap.from_list('custom diverging', ['#C56FE9', '#FFFFFF', '#3A9016'], N=256)

    f, (ax1, ax2) = plt.subplots(1, 2, figsize=(6, 2.5))
    asc_new = ax1.imshow(okada_asc, cmap=asc_cmap, vmin=-0.2, vmax=0.2)
    ax1.set(title='Ascending LOS', xticks=[], yticks=[])
    dsc_new = ax2.imshow(okada_dsc, cmap=dsc_cmap, vmin=-0.2, vmax=0.2)
    ax2.set(title='Descending LOS', xticks=[], yticks=[])
    f.colorbar(asc_new, ax=ax1, shrink=0.6, ticks=[-0.2, 0.2], format=mticker.FixedFormatter(['towards', 'away']))
    f.colorbar(dsc_new, ax=ax2, shrink=0.6, ticks=[-0.2, 0.2], format=mticker.FixedFormatter(['towards', 'away']))
    f.patch.set_alpha(0.0)
    plt.tight_layout()
    plt.savefig('new_okada.svg', dpi=300)


def plot_base_mogi(mogi_asc, mogi_dsc):
    base_cmap = LinearSegmentedColormap.from_list('custom diverging', ['#FF0000', '#FFFFFF', '#0000FF'], N=256)
    f, (ax1, ax2) = plt.subplots(1, 2, figsize=(6, 2.5))
    asc_base = ax1.imshow(mogi_asc, cmap=base_cmap, vmin=-2, vmax=2)
    ax1.set(title='Ascending LOS', xticks=[], yticks=[])
    dsc_base = ax2.imshow(mogi_dsc, cmap=base_cmap, vmin=-2, vmax=2)
    ax2.set(title='Descending LOS', xticks=[], yticks=[])
    f.colorbar(asc_base, ax=ax1, shrink=0.6, ticks=[-2, 2], format=mticker.FixedFormatter(['towards', 'away']))
    f.colorbar(dsc_base, ax=ax2, shrink=0.6, ticks=[-2, 2], format=mticker.FixedFormatter(['towards', 'away']))
    f.patch.set_alpha(0.0)
    plt.tight_layout()
    plt.savefig('base_mogi.svg', dpi=300)


def plot_new_mogi(mogi_asc, mogi_dsc):
    asc_cmap = LinearSegmentedColormap.from_list('custom diverging', ['#3A71E9', '#FFFFFF', '#C58E16'], N=256)
    dsc_cmap = LinearSegmentedColormap.from_list('custom diverging', ['#C56FE9', '#FFFFFF', '#3A9016'], N=256)

    f, (ax1, ax2) = plt.subplots(1, 2, figsize=(6, 2.5))
    asc_base = ax1.imshow(mogi_asc, cmap=asc_cmap, vmin=-2, vmax=2)
    ax1.set(title='Ascending LOS', xticks=[], yticks=[])
    dsc_base = ax2.imshow(mogi_dsc, cmap=dsc_cmap, vmin=-2, vmax=2)
    ax2.set(title='Descending LOS', xticks=[], yticks=[])
    f.colorbar(asc_base, ax=ax1, shrink=0.6, ticks=[-2, 2], format=mticker.FixedFormatter(['towards', 'away']))
    f.colorbar(dsc_base, ax=ax2, shrink=0.6, ticks=[-2, 2], format=mticker.FixedFormatter(['towards', 'away']))
    f.patch.set_alpha(0.0)
    plt.tight_layout()
    plt.savefig('new_mogi.svg', dpi=300)


if __name__ == '__main__':
    p_vec_asc, p_vec_dsc = get_look_vectors()

    okada_asc, okada_dsc = create_okada(90, 85, p_vec_asc, p_vec_dsc)
    mogi_asc, mogi_dsc = create_mogi(100, 100, p_vec_asc, p_vec_dsc)

    plot_base_okada(okada_asc, okada_dsc)
    plot_new_okada(okada_asc, okada_dsc)

    plot_base_mogi(mogi_asc, mogi_dsc)
    plot_new_mogi(mogi_asc, mogi_dsc)
